"""Simulate the lines to the screen through their ribbon, all fourteen wires at once.

    Pi -- (56 ohm) -- track -- 330 ohm at the ribbon -- wire -- input of the module

One of the fourteen wires is ground. Every other wire forms a loop with that one, so an edge on
one line moves all the others. The resistors where the tracks end slow the edges down until
each neighbour stays within its level. They also end the waves that the open inputs send back.

What is not known runs from one limit to the other: the ribbon, which has no data sheet; the
capacitance of an input with the copper in front of it; how strong and fast the Pi is. All
lines of the Pi count as equally strong. Left out are the tracks on the Pi and on the module,
which are a few centimetres long, and the losses, which would only take from the noise.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import product

import numpy as np

from pcb.harness.checks.pcbnew.line_network import GROUND, LineNetwork
from pcb.harness.checks.pcbnew.sheet_network import Array
from shared.components.display_ribbon import DISPLAY_RIBBON_LENGTH_MM
from shared.electronics.display_connector import DisplayConnectorPin as Pin
from shared.electronics.references import ComponentReference as Ref

from ..design_rules import SCREEN_CLOCK_TRACK_MM
from ..power.contract import capacitance, resistance
from .clock_edges import (
    DISPLAY_CLOCK_TRACK_MM,
    DISPLAY_TRACK_MM,
    MODULE_INPUT,
    PI_5_STRONG_OUTPUT,
    PI_OUTPUT,
    RIBBON_PIECE_FARADS,
    TRACK_WIDTH_MM,
    Line,
    track,
)
from .levels.chips import BSS138_DRAIN_PF, BSS138_GATE_PF

# --- The wires ---------------------------------------------------------------

# Every wire but the one that the voltages count from.
WIRES = tuple(pin for pin in Pin if pin is not Pin.GROUND)
_VACUUM_HENRIES_PER_MM = 2e-10  # The magnetic constant over two pi.
_LIGHT_MM_PER_SECOND = 2.99792458e11


@dataclass(frozen=True)
class Ribbon:
    """Parallel wires in a row, with insulation and air around them taken as one material."""

    pitch_mm: float
    radius_mm: float
    permittivity: float

    def henries(self) -> Array:
        """Per millimetre, with the ground wire as the way back of every current.

        The usual formula for wires that are thin beside the distance between them.
        """
        places = self.pitch_mm * np.array([float(int(pin)) for pin in WIRES])
        to_ground = np.abs(places - self.pitch_mm * int(Pin.GROUND))
        apart = np.abs(places[:, None] - places)
        np.fill_diagonal(apart, self.radius_mm)
        ratio: Array = np.outer(to_ground, to_ground) / (apart * self.radius_mm)
        return _VACUUM_HENRIES_PER_MM * np.log(ratio)

    def farads(self) -> Array:
        """Per millimetre. A wave is as fast as light in the material around the wires."""
        slowness = self.permittivity / _LIGHT_MM_PER_SECOND**2
        inverse: Array = np.linalg.inv(self.henries())
        return slowness * inverse


# Stranded wires AWG 26 to 22 have a radius of 0.24 to 0.38 mm. They lie side by side in a flat
# ribbon or as far apart as the pins. Around them are PVC, with a permittivity of 3 to 4, and
# air.
RIBBONS = tuple(
    Ribbon(*values) for values in product((1.27, 2.54), (0.24, 0.38), (1.3, 2.5))
)

# --- The lines ---------------------------------------------------------------


@dataclass(frozen=True)
class ScreenLine:
    """One line that the Pi moves, from its pin to the ribbon."""

    volts: float
    at_pi_ohms: float
    track: Line
    at_ribbon_ohms: float
    # Behind the resistor on this board, and at the end of the wire beside the input itself.
    board_farads: float = RIBBON_PIECE_FARADS[1]
    module_farads: float = 0.0


def _slow_line(at_ribbon: Ref) -> ScreenLine:
    return ScreenLine(
        PI_OUTPUT.volts,
        0.0,
        track(DISPLAY_TRACK_MM, TRACK_WIDTH_MM),
        resistance(at_ribbon).typical,
    )


def _fast_line(at_pi: Ref, at_ribbon: Ref) -> ScreenLine:
    return ScreenLine(
        PI_OUTPUT.volts,
        resistance(at_pi).typical,
        track(DISPLAY_CLOCK_TRACK_MM, SCREEN_CLOCK_TRACK_MM),
        resistance(at_ribbon).typical,
    )


# Touch lines have a protection diode of up to 5 pF (SRV05-4, p2). A MOSFET of the touch bus adds
# its drain on each side of the ribbon, and the backlight ends at the gate of the same MOSFET.
_DIODE_FARADS = 5e-12
_DRAIN_FARADS, _GATE_FARADS = 1e-12 * BSS138_DRAIN_PF, 1e-12 * BSS138_GATE_PF


def _touch_bus_line(at_ribbon: Ref) -> ScreenLine:
    """The MOSFET passes the falling edge on to the 5 V side; upwards only a pull-up moves it."""
    return replace(
        _slow_line(at_ribbon),
        volts=5.0,
        board_farads=RIBBON_PIECE_FARADS[1] + _DIODE_FARADS + _DRAIN_FARADS,
        module_farads=_DRAIN_FARADS,
    )


SCREEN_LINES: Mapping[Pin, ScreenLine] = {
    Pin.DISPLAY_SELECT_N: _slow_line(Ref.DISPLAY_SELECT_SERIES),
    Pin.DISPLAY_RESET_N: _slow_line(Ref.DISPLAY_RESET_SERIES),
    Pin.DATA_OR_COMMAND: _slow_line(Ref.DISPLAY_COMMAND_SERIES),
    Pin.DATA_TO_DISPLAY: _fast_line(
        Ref.DISPLAY_DATA_SERIES, Ref.DISPLAY_DATA_CABLE_SERIES
    ),
    Pin.CLOCK: _fast_line(Ref.DISPLAY_CLOCK_SERIES, Ref.DISPLAY_CLOCK_CABLE_SERIES),
    Pin.BACKLIGHT: replace(
        _slow_line(Ref.BACKLIGHT_SERIES),
        board_farads=capacitance(Ref.BACKLIGHT_FILTER).minimum,
        module_farads=_GATE_FARADS,
    ),
    Pin.TOUCH_CLOCK: _touch_bus_line(Ref.TOUCH_SCL_SERIES),
    Pin.TOUCH_RESET_N: replace(
        _slow_line(Ref.TOUCH_RESET_SERIES),
        board_farads=RIBBON_PIECE_FARADS[1] + _DIODE_FARADS,
    ),
    Pin.TOUCH_DATA: _touch_bus_line(Ref.TOUCH_SDA_SERIES),
}
# The touch bus only falls fast. All other lines have edges of both directions.
FALLING_ONLY = (Pin.TOUCH_CLOCK, Pin.TOUCH_DATA)
# From the strongest output, that of a Raspberry Pi 5, to the weakest, that of a 4B.
DRIVER_OHMS = (PI_5_STRONG_OUTPUT.ohms[0], 20.0, 45.0, 100.0, PI_OUTPUT.ohms[1])

# --- Simulation --------------------------------------------------------------

# A section is 25 mm long in the ribbon and 32 mm in the longest track. An edge of 1 ns covers
# 150 mm. Twice as many sections, or half of the time step, move no result of a transfer by more
# than 0.2 ns or 7 mV.
_RIBBON_SECTIONS, _TRACK_SECTIONS = 8, 5
STEP_SECONDS = 100e-12
# By then the slowest edge has settled to within 1 %.
_END_SECONDS = 150e-9
# What the capacitors C151 and C152 on this board are for an edge. The module has none on its
# 5 V, only one behind its regulator.
_JOINED_OHMS = 0.05


@dataclass(frozen=True)
class Corner:
    """One limit of everything that is not known."""

    ribbon: Ribbon
    driver_ohms: float
    edge_seconds: float
    # 0 for the lowest impedance of the tracks and 1 for the highest.
    impedance: int
    input_farads: float


def corners(driver_ohms: Sequence[float] = DRIVER_OHMS) -> Iterator[Corner]:
    for values in product(
        RIBBONS, driver_ohms, PI_OUTPUT.edge_seconds, (0, 1), MODULE_INPUT.farads
    ):
        yield Corner(*values)


@dataclass(frozen=True)
class Responses:
    """What the edge of each line alone does at the input of every line, in volt."""

    # The order of the lines in both directions of the table.
    lines: tuple[Pin, ...]
    # By time, by the line that is watched and by the line that rises.
    volts: Array

    def of(self, watched: Pin, moved: Pin) -> Array:
        """A rising edge of ``moved``. A falling one does the opposite."""
        return self.volts[:, self.lines.index(watched), self.lines.index(moved)]


def responses(
    corner: Corner, lines: Mapping[Pin, ScreenLine] = SCREEN_LINES
) -> Responses:
    network = LineNetwork()
    at_board = {pin: f"board {pin.name}" for pin in WIRES}
    at_module = {pin: f"module {pin.name}" for pin in WIRES}
    for pin, line in lines.items():
        start, end = f"pi {pin.name}", f"track {pin.name}"
        network.output(start, corner.driver_ohms + line.at_pi_ohms)
        ohms = line.track.ohms[corner.impedance]
        network.lines(
            (start,),
            (end,),
            np.array([[line.track.seconds * ohms]]),
            np.array([[line.track.seconds / ohms]]),
            _TRACK_SECTIONS,
        )
        network.resistor(end, at_board[pin], line.at_ribbon_ohms)
        network.capacitor(at_board[pin], GROUND, line.board_farads)
        network.capacitor(
            at_module[pin], GROUND, corner.input_farads + line.module_farads
        )
    _resting_wires(network, at_board, at_module, corner.input_farads)
    network.lines(
        tuple(at_board.values()),
        tuple(at_module.values()),
        DISPLAY_RIBBON_LENGTH_MM * corner.ribbon.henries(),
        DISPLAY_RIBBON_LENGTH_MM * corner.ribbon.farads(),
        _RIBBON_SECTIONS,
    )
    volts = network.edges(
        corner.edge_seconds,
        _END_SECONDS,
        STEP_SECONDS,
        [at_module[pin] for pin in lines],
    )
    heights = np.array([line.volts for line in lines.values()])
    return Responses(tuple(lines), volts * heights)


def _resting_wires(
    network: LineNetwork,
    at_board: Mapping[Pin, str],
    at_module: Mapping[Pin, str],
    input_farads: float,
) -> None:
    """The supply and the three wires that no edge of the Pi moves."""
    network.resistor(at_board[Pin.FIVE_VOLTS], GROUND, _JOINED_OHMS)
    for pin, series in (
        (Pin.DATA_FROM_DISPLAY, Ref.DISPLAY_ANSWER_SERIES),
        (Pin.TOUCH_INTERRUPT_N, Ref.TOUCH_INTERRUPT_SERIES),
    ):
        network.resistor(at_board[pin], GROUND, resistance(series).typical)
        network.capacitor(at_module[pin], GROUND, input_farads)
    for pin in (Pin.FIVE_VOLTS, Pin.CARD_SELECT_N):
        network.capacitor(at_module[pin], GROUND, input_farads)
