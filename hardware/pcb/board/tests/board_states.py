"""The states in which every part of the board has to hold, with the voltage of every net.

A state says what stands on the supplies. A net that a chip or the Pi drives has the supply
of its driver or zero, and the resistors decide the rest.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from itertools import pairwise

from pcb.board.board import Board
from pcb.board.nets import (
    TERMINATED_TURNS,
    BoardNet,
    led_link,
    led_link_source,
    square_net,
)
from pcb.board.power.contract import resistance
from pcb.board.power.efuse import overvoltage_window
from pcb.board.power.node_voltages import (
    SHORT_OHMS,
    Link,
    node_volts,
    resistor_links,
)
from pcb.board.power.wrong_supply import WRONG_SUPPLY_VOLTS
from pcb.harness import BoardComponent, Net, NetConnection
from shared.components.power_supply import POWER_SUPPLY_OUTPUT_VOLTS
from shared.dimensions import BOARD_SQUARES
from shared.electronics.references import ComponentReference as Ref
from shared.wiring import HostSignal

# The most that an approved supply gives: 5 % load and 2 % line regulation (product brief
# of the 15 W supply, page 3).
APPROVED_SUPPLY_VOLTS_MAX = POWER_SUPPLY_OUTPUT_VOLTS * 1.07
# The eFuse lets every supply through up to its highest trip voltage.
TRIP_VOLTS_MAX = overvoltage_window(
    resistance(Ref.EFUSE_OVERVOLTAGE_TOP), resistance(Ref.EFUSE_OVERVOLTAGE_BOTTOM)
).rising.maximum
# Assumed: no document gives a tolerance for the 3.3 V of the Pi.
THREE_VOLTS_MAX = 3.3 * 1.05
# What the board may take from the two 3.3 V pins of the Pi for a moment. This is its own
# budget. No document of Raspberry Pi has a limit for these pins; they hang on the
# regulator that also feeds the Pi itself.
THREE_VOLT_BUDGET_AMPS = 0.30
# TI SLVSFC9C, section 6.3: the capacitors on these pins of the eFuse need a rating of the
# input voltage plus 5 V, and of 4 V. So that is what the pins can reach.
SLEW_PIN_VOLTS_ABOVE_INPUT = 5.0
TIMER_PIN_VOLTS = 4.0
# ST AN5225 revision 7, table 6: the most that a supply puts on a 5.1 kohm resistor.
CC_VOLTS_MAX = 2.04


@dataclass(frozen=True)
class BoardState:
    """The supplies of one state in volts. ``forced`` holds nets that something touches."""

    name: str
    vbus: float
    five_volts: float = 0.0
    led_5v: float = 0.0
    three_volts: float = 0.0
    rocker_closed: bool = True
    forced: Mapping[Net, float] = field(default_factory=dict[Net, float])


def _running(volts: float) -> BoardState:
    return BoardState(
        f"running at {volts:.2f} V", volts, volts, volts, three_volts=THREE_VOLTS_MAX
    )


HIGHEST_APPROVED = _running(APPROVED_SUPPLY_VOLTS_MAX)
WRONG_SUPPLY = BoardState("wrong supply, rocker on", WRONG_SUPPLY_VOLTS)
STATES = (
    HIGHEST_APPROVED,
    _running(TRIP_VOLTS_MAX),
    BoardState("LEDs off", TRIP_VOLTS_MAX, TRIP_VOLTS_MAX, 0.0, THREE_VOLTS_MAX),
    BoardState("switched off", TRIP_VOLTS_MAX, rocker_closed=False),
    WRONG_SUPPLY,
    BoardState("wrong supply, rocker off", WRONG_SUPPLY_VOLTS, rocker_closed=False),
    # The CC contacts of the socket lie beside its supply contacts.
    BoardState(
        "wrong supply, both CC contacts touch it",
        WRONG_SUPPLY_VOLTS,
        forced={
            BoardNet.USB_CC1: WRONG_SUPPLY_VOLTS,
            BoardNet.USB_CC2: WRONG_SUPPLY_VOLTS,
        },
    ),
    BoardState(
        "rocker lead touches ground",
        TRIP_VOLTS_MAX,
        forced={BoardNet.ROCKER_SUPPLY: 0.0},
    ),
)


def joined_pins(part: BoardComponent[StrEnum]) -> dict[str, Net]:
    """The net of every pin of a part, by pin number, without the pins left open."""
    return {
        endpoint.pin: connection.net
        for endpoint, connection in part.pin_connections()
        if isinstance(connection, NetConnection)
    }


def state_volts(board: Board, state: BoardState) -> Iterator[Mapping[Net, float]]:
    """The voltage of every net: with all drivers high, with all low, and with none."""
    links = list(resistor_links(board).values())
    if state.rocker_closed:
        links.append(Link(BoardNet.ROCKER_SUPPLY, BoardNet.ROCKER_ON, SHORT_OHMS))
    supplies, drivers = _supplies(state), dict(_drivers(state))
    yield node_volts(links, drivers | supplies)
    yield node_volts(links, dict.fromkeys(drivers, 0.0) | supplies)
    # Without a driver only the resistors pull. A net that they do not reach stays at 0 V.
    floating: dict[Net, float] = dict.fromkeys(BoardNet, 0.0)
    yield floating | node_volts(links, supplies)


def _supplies(state: BoardState) -> dict[Net, float]:
    return {
        BoardNet.GROUND: 0.0,
        BoardNet.VBUS: state.vbus,
        BoardNet.FIVE_VOLTS: state.five_volts,
        BoardNet.LED_5V: state.led_5v,
        BoardNet.THREE_VOLTS_THREE: state.three_volts,
        **state.forced,
    }


def _drivers(state: BoardState) -> Iterator[tuple[Net, float]]:
    """Every driven net with the most that its driver can put on it."""
    # The Pi, or a chip that answers it with a supply of 3.3 V.
    for signal in HostSignal:
        yield BoardNet(signal.value), state.three_volts
    for square in BOARD_SQUARES.led_chain:
        yield square_net(square.position), state.three_volts
    # The buffer and the LEDs.
    for net in (BoardNet.LED_DATA_BUF, BoardNet.LED_CLK_BUF):
        yield net, state.led_5v
    for source, receiver in pairwise(BOARD_SQUARES.led_chain):
        for net in led_link(source.position, receiver.position):
            yield net, state.led_5v
    for turn in TERMINATED_TURNS:
        yield led_link_source(*turn), state.led_5v
    # The setting pins of the two switches. Their chips measure through them only while
    # they pass current, so the output voltage is the most.
    yield BoardNet.EFUSE_ILM, state.five_volts
    yield BoardNet.LED_SWITCH_ILIM, state.led_5v
    yield BoardNet.EFUSE_DVDT, state.vbus + SLEW_PIN_VOLTS_ABOVE_INPUT
    yield BoardNet.EFUSE_ITIMER, TIMER_PIN_VOLTS
    # The USB supply.
    for net in (BoardNet.USB_CC1, BoardNet.USB_CC2):
        yield net, CC_VOLTS_MAX
