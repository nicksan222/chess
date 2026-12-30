"""What the routed copper has to do beyond KiCad's rules, judged on the finished board.

- Supplies: the voltage they lose, at 60 C and with the copper of `stackup.py`. The limits
  are the resistances that `power/supply.py` counts with, so its voltages hold.
- Supplies: how warm their current makes each via and plated pin, see `supply_holes.py`.
- I2C: how fast the released lines rise.
- Clocks: ground beside every part of them, and beside every layer change.
- All other signals: no slot in the ground across them.
- Planes: each in one piece. In2 has two, one for each of its nets. No gap inside a plane
  is finer than the shop makes, so the model of the supplies knows where current flows.

All of it is calculated from the board file. Nothing here was measured on a real board.
"""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from itertools import pairwise
from multiprocessing import get_context
from typing import TYPE_CHECKING, Protocol

import pcbnew

from pcb.board.nets import BoardNet, led_link
from pcb.board.power.contract import resistance
from pcb.board.power.spread import Spread
from pcb.board.power.supply import (
    FIVE_VOLT_PLANE_OHMS,
    GROUND_PLANE_OHMS,
    INPUT_COPPER_OHMS,
    LED_COPPER_OHMS,
    PATH_AMPS,
    SENSOR_AMPS,
    SHARED_COPPER_OHMS,
)
from pcb.board.shop_limits import OUTSIDE_GAP
from pcb.board.signals.levels.attached import MODULE_PULL_UP
from pcb.board.signals.levels.chips import BSS138_DRAIN_PF, BSS138_GATE_PF
from pcb.board.signals.levels.raspberry_pi import PI_BUS_PULL_UP
from pcb.board.stackup import COPPER_MM, OUTER_DIELECTRIC
from pcb.board.supply_holes import hole_limits
from pcb.harness import Endpoint
from pcb.harness.checks.pcbnew.ampacity import RailModel
from pcb.harness.checks.pcbnew.bus_timing import BusLoad, rise_time_ns
from pcb.harness.checks.pcbnew.clock_ground import (
    check_clock_return,
    check_ground_beside,
)
from pcb.harness.checks.pcbnew.plane_gaps import check_plane_gaps
from pcb.harness.checks.pcbnew.planes import check_planes
from shared.dimensions import BOARD_SQUARES
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

if TYPE_CHECKING:
    from pathlib import Path

    from pcb.board.board import Board

SUPPLIES = (
    BoardNet.GROUND,
    BoardNet.VBUS,
    BoardNet.FIVE_VOLTS,
    BoardNet.LED_5V,
    BoardNet.THREE_VOLTS_THREE,
    BoardNet.SCREEN_5V,
)

# Limits that six layers have to meet, see `docs/hardware.md`. The first covers +5V alone,
# without its ground.
FIVE_VOLT_DROP_MV = 50.0
SENSOR_BUS_RISE_NS = 500.0
# The touch bus is software I2C (`i2c-gpio`). The image sets its delay to 6 us: at most 83 kHz.
# The I2C specification (NXP UM10204, table 10) allows 1000 ns at this speed.
TOUCH_BUS_RISE_NS = 1000.0
# A third of a percent of the supply, which no part on it can notice.
THREE_VOLT_DROP_MV = 10.0

# TCA9554 (SCPS233E, table 6.5): at most 9.5 pF on SDA and 8 pF on SCL. The Pi, the clamps of the
# touch bus and the resistors are below that.
PIN_PF = 9.5
# Assumed: what the wire of the ribbon and the tracks of the module add to a line.
RIBBON_PF = 25.0

# Cells of the copper model. Half of this moves the +5V drop by less than 1 % and that of
# the ground planes by 2 to 3 %, in both cases without a change of verdict.
CELL_MM = 0.5
TEMPERATURE_C = 60.0
# A signal may cross the clearance around its own plug, 2.4 mm at the pins of the rocker
# header, but no slot.
SIGNAL_GROUND_REACH_MM = 3.0
# The finest gap that the shop etches regularly. KiCad compares no copper of one net.
FINEST_PLANE_GAP_MM = OUTSIDE_GAP.regular_mm
WORKERS = 4


class CopperLimit(Protocol):
    """One question to the finished board."""

    def check(self, board: pcbnew.BOARD) -> str:
        """The calculated value in words; ``ValueError`` if the board fails."""
        ...


@dataclass(frozen=True)
class Leg:
    """One way of a supply current: along a net, from a pin to the pins that draw it.

    ``at`` names the pins whose voltage counts, if they are not the loads.
    """

    net: BoardNet
    source: Endpoint
    loads: tuple[tuple[Endpoint, float], ...]
    at: tuple[Endpoint, ...] = ()


@dataclass(frozen=True)
class DropLimit:
    """The most that a supply may lose on all its legs, such as the way there and back."""

    name: str
    legs: tuple[Leg, ...]
    most_mv: float
    cell_mm: float = CELL_MM

    def check(self, board: pcbnew.BOARD) -> str:
        model = RailModel(COPPER_MM, TEMPERATURE_C, self.cell_mm)
        drop_mv = sum(
            model.drop_mv(board, leg.net, leg.source, dict(leg.loads), leg.at)
            for leg in self.legs
        )
        text = f"{self.name} loses {drop_mv:.1f} mV of {self.most_mv:.1f} mV allowed"
        return _judge(text, holds=drop_mv <= self.most_mv)


@dataclass(frozen=True)
class RiseLimit:
    """The longest rise of an I2C line from 30 to 70 percent of its supply."""

    net: BoardNet
    pull_up: Spread
    most_ns: float
    load: BusLoad

    def check(self, board: pcbnew.BOARD) -> str:
        rise_ns = rise_time_ns(
            board, self.net, self.pull_up.maximum, self.load, OUTER_DIELECTRIC
        )
        text = f"{self.net.label} rises in {rise_ns:.0f} ns of {self.most_ns:.0f} ns allowed"
        return _judge(text, holds=rise_ns <= self.most_ns)


@dataclass(frozen=True)
class ClockGround:
    clocks: tuple[BoardNet, ...]

    def check(self, board: pcbnew.BOARD) -> str:
        check_clock_return(board, self.clocks, BoardNet.GROUND)
        return f"{len(self.clocks)} clock nets have ground beside all of their copper"


@dataclass(frozen=True)
class SignalGround:
    signals: tuple[BoardNet, ...]

    def check(self, board: pcbnew.BOARD) -> str:
        check_ground_beside(
            board, self.signals, BoardNet.GROUND, SIGNAL_GROUND_REACH_MM
        )
        return f"no slot in the ground crosses the other {len(self.signals)} signals"


@dataclass(frozen=True)
class WholePlanes:
    def check(self, board: pcbnew.BOARD) -> str:
        check_planes(board)
        return "every plane and pour is one piece of copper"


@dataclass(frozen=True)
class PlaneGaps:
    finest_mm: float

    def check(self, board: pcbnew.BOARD) -> str:
        check_plane_gaps(board, self.finest_mm)
        return f"no plane has a gap under {self.finest_mm} mm in its own copper"


def _judge(text: str, *, holds: bool) -> str:
    if not holds:
        raise ValueError(text)
    return text


# --- The limits of this board -------------------------------------------------


def copper_limits(board: Board) -> tuple[CopperLimit, ...]:
    return (
        *_supply_limits(board),
        *hole_limits(board),
        *(
            RiseLimit(net, PI_BUS_PULL_UP, SENSOR_BUS_RISE_NS, BusLoad(PIN_PF))
            for net in (BoardNet.I2C_SDA, BoardNet.I2C_SCL)
        ),
        *_touch_bus_limits(),
        ClockGround(clock_nets()),
        SignalGround(other_signals()),
        WholePlanes(),
        PlaneGaps(FINEST_PLANE_GAP_MM),
    )


def _touch_bus_limits() -> Iterator[RiseLimit]:
    """Each side of a level shifter alone. While it joins them, no line rises more slowly."""
    for pi_side, pull_up, screen_side in (
        (BoardNet.TOUCH_SDA, Ref.TOUCH_SDA_PULL_UP, BoardNet.TOUCH_SDA_5V),
        (BoardNet.TOUCH_SCL, Ref.TOUCH_SCL_PULL_UP, BoardNet.TOUCH_SCL_5V),
    ):
        yield RiseLimit(
            pi_side,
            resistance(pull_up),
            TOUCH_BUS_RISE_NS,
            # Behind the resistor: the source of the MOSFET with its gate, and a few millimetres
            # of track.
            BusLoad(PIN_PF, BSS138_GATE_PF + PIN_PF),
        )
        yield RiseLimit(
            screen_side,
            MODULE_PULL_UP,
            TOUCH_BUS_RISE_NS,
            # The module has the same MOSFET at the other end of the ribbon.
            BusLoad(PIN_PF, 2 * BSS138_DRAIN_PF + RIBBON_PF),
        )


def clock_nets() -> tuple[BoardNet, ...]:
    """The display clock and the LED clock, from the Pi to the last LED."""
    chain = (square.position for square in BOARD_SQUARES.led_chain)
    links = (led_link(source, receiver) for source, receiver in pairwise(chain))
    return (
        BoardNet.LCD_SCLK,
        BoardNet.LCD_SCLK_R,
        BoardNet.LCD_SCLK_CABLE,
        BoardNet.LED_CLK,
        BoardNet.LED_CLK_R,
        BoardNet.LED_CLK_IN,
        BoardNet.LED_CLK_BUF,
        BoardNet.LED_CLK_5V,
        *(clock for _, clock in links),
    )


def other_signals() -> tuple[BoardNet, ...]:
    """Every net that is neither a clock nor a supply."""
    judged = {*clock_nets(), *SUPPLIES}
    return tuple(net for net in BoardNet if net not in judged)


def _supply_limits(board: Board) -> tuple[DropLimit, ...]:
    """Each supply at the most that it can carry, against what the calculations assume.

    A ground current enters by one of the four contacts of the socket, and 3.3 V by one of
    the two pins of the header. Both make the drop come out too large.
    """
    header = board.host_header.reference
    leds = {led.reference for led in board.leds.values()}
    three_volts = BoardNet.THREE_VOLTS_THREE
    sensing = {pin.reference for pin in board.net_members(three_volts)}
    sensing -= {header}

    def leg(
        net: BoardNet,
        source: str,
        *loads: tuple[set[str], float],
        at: set[str] | None = None,
    ) -> Leg:
        """The parts of each load share its current evenly, pin by pin."""
        shares: list[tuple[Endpoint, float]] = []
        for references, amps in loads:
            pins = _pins(board, net, references)
            shares.extend((pin, amps / len(pins)) for pin in pins)
        watched = tuple(_pins(board, net, at or set()))
        return Leg(net, _pins(board, net, {source})[0], tuple(shares), watched)

    return (
        # Backwards, from the input switch to the contacts: they share the current like loads.
        DropLimit(
            "VBUS from the socket to the input switch",
            (leg(BoardNet.VBUS, Ref.INPUT_SWITCH, ({Ref.POWER_INPUT}, PATH_AMPS)),),
            1000 * INPUT_COPPER_OHMS * PATH_AMPS,
        ),
        DropLimit(
            "+5V from the input switch to the Pi",
            (leg(BoardNet.FIVE_VOLTS, Ref.INPUT_SWITCH, ({header}, PATH_AMPS)),),
            min(FIVE_VOLT_DROP_MV, 1000 * FIVE_VOLT_PLANE_OHMS * PATH_AMPS),
        ),
        DropLimit(
            "ground from the Pi to the socket",
            (leg(BoardNet.GROUND, Ref.POWER_INPUT, ({header}, PATH_AMPS)),),
            1000 * GROUND_PLANE_OHMS * PATH_AMPS,
        ),
        DropLimit(
            "the way from the input switch to the farthest LED and back",
            (
                leg(
                    BoardNet.FIVE_VOLTS,
                    Ref.INPUT_SWITCH,
                    ({Ref.LED_SWITCH}, LED_FRAME_AMPS_MAX),
                ),
                leg(BoardNet.LED_5V, Ref.LED_SWITCH, (leds, LED_FRAME_AMPS_MAX)),
                leg(BoardNet.GROUND, Ref.POWER_INPUT, (leds, LED_FRAME_AMPS_MAX)),
            ),
            1000 * LED_COPPER_OHMS * LED_FRAME_AMPS_MAX,
        ),
        # What the Pi's current takes off the LEDs, which draw nothing here.
        DropLimit(
            "the way that the Pi shares with the LEDs",
            (
                leg(
                    BoardNet.FIVE_VOLTS,
                    Ref.INPUT_SWITCH,
                    ({header}, PATH_AMPS),
                    at={Ref.LED_SWITCH},
                ),
                leg(BoardNet.GROUND, Ref.POWER_INPUT, ({header}, PATH_AMPS), at=leds),
            ),
            1000 * SHARED_COPPER_OHMS * PATH_AMPS,
        ),
        DropLimit(
            "+3V3 from the Pi to the farthest part",
            (leg(three_volts, header, (sensing, SENSOR_AMPS)),),
            THREE_VOLT_DROP_MV,
        ),
    )


def _pins(board: Board, net: BoardNet, references: set[str]) -> list[Endpoint]:
    return [pin for pin in board.net_members(net) if pin.reference in references]


# --- Running them --------------------------------------------------------------


def check_limits(limits: tuple[CopperLimit, ...], board_path: Path) -> tuple[str, ...]:
    """What every limit found, or all failures at once.

    Each limit gets a process and reads the board file itself. The processes start afresh:
    a copy of this one would wait for ever for a lock that KiCad's library holds in it.
    """
    with ProcessPoolExecutor(WORKERS, mp_context=get_context("spawn")) as pool:
        runs = [pool.submit(_check, limit, str(board_path)) for limit in limits]
        problems = [str(error) for run in runs if (error := run.exception())]
    if problems:
        raise ValueError("routed copper fails: " + "; ".join(problems))
    return tuple(run.result() for run in runs)


def _check(limit: CopperLimit, board_path: str) -> str:
    return limit.check(pcbnew.LoadBoard(board_path))
