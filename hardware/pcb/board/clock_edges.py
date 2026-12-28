"""Simulations of the four fast lines, from their driver to the input at the far end.

    driver -- series resistor -- track -- (cable) -- input capacitance

A driver in series with its resistor should match the track. If the two are too small, the
far end rings beyond the rating of the input. If they are too large, the level creeps up
in steps, and a slow or wavy edge can count as two clocks.

The models do not know:

- How strong and how fast the two drivers really are. Their sheets state only the weakest
  output, so the strongest output and both edge times are assumptions.
- The tracks on the Pi and inside the display module, and the vias. A few centimetres in
  front of the series resistor are not matched, and add some ringing.
- Losses, crosstalk, gaps in the ground plane and the protection diodes of the inputs. The
  diodes would cut the peaks off, so the simulated peaks are too high rather than too low.
- How far apart the Pi puts out the edges of clock and data.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, replace
from itertools import product
from math import sqrt

from pcb.harness.base.spice.render.program import SpiceProgram
from pcb.harness.checks.pcbnew.bus_timing import outer_track_pf_per_mm
from shared.components.display_cable import DISPLAY_CABLE_LENGTH_MM
from shared.electronics.references import ComponentReference as Ref

from .power.contract import resistance
from .power.spread import Spread
from .stackup import OUTER_DIELECTRIC

# Smallest and largest value.
type Range = tuple[float, float]

LIGHT_MM_PER_SECOND = 2.998e11


@dataclass(frozen=True)
class Driver:
    """An output, as a voltage that rises evenly behind a resistance."""

    volts: float
    # From the strongest output to the weakest.
    ohms: Range
    edge_seconds: Range


@dataclass(frozen=True)
class Line:
    """A track or cable without losses."""

    ohms: Range
    seconds: float


@dataclass(frozen=True)
class Receiver:
    """An input: the levels it must see, what it survives, and how it loads the line."""

    low_volts: float
    high_volts: float
    rating_volts: Range
    farads: Range
    # The shortest clock pulse that it accepts.
    pulse_seconds: float


@dataclass(frozen=True)
class ClockLink:
    """One fast line from its driver to the input that listens to it."""

    driver: Driver
    series_ohms: Spread
    lines: tuple[Line, ...]
    receiver: Receiver


def track(length_mm: float, width_mm: float) -> Line:
    """A track on an outer face, one sheet of prepreg away from its ground plane.

    Its capacitance with and without the prepreg gives both its speed and its impedance.
    Assumed: 15 % either way, because the board is ordered without controlled impedance.
    """
    loaded = outer_track_pf_per_mm(width_mm, OUTER_DIELECTRIC)
    in_air = outer_track_pf_per_mm(width_mm, replace(OUTER_DIELECTRIC, epsilon_r=1.0))
    ohms = 1e12 / (LIGHT_MM_PER_SECOND * sqrt(loaded * in_air))
    seconds = length_mm * sqrt(loaded / in_air) / LIGHT_MM_PER_SECOND
    return Line((0.85 * ohms, 1.15 * ohms), seconds)


# --- The three links of this board -------------------------------------------
# Width and longest length of their tracks. `strip_wiring_test` holds the plan to these; the
# LED lines keep 20 mm for the last link to the buffer. The first LED link is not planned.
TRACK_WIDTH_MM = 0.20
DISPLAY_TRACK_MM = 160.0
LED_BUFFER_TRACK_MM = 320.0
FIRST_LED_TRACK_MM = 80.0

# Raspberry Pi documentation, GPIO voltage specifications at the default drive strength:
# at least 3.0 V at 2 mA (3B, Zero 2 W) or 2.6 V at 4 mA (4B), so at most 150 or 175 ohm.
# Assumed: the strongest output and the edge times.
PI_OUTPUT = Driver(volts=3.3, ohms=(20.0, 175.0), edge_seconds=(1e-9, 3e-9))
# SCLS264R 5.4: from 4.4 V without a load to 3.8 V at 8 mA, so at most 75 ohm. Assumed:
# the strongest output and the edge times.
BUFFER_OUTPUT = Driver(volts=5.0, ohms=(15.0, 75.0), edge_seconds=(1e-9, 3e-9))

# ST7796S V1.0, at the 3.3 V of the Pi: levels of 30 and 70 % (page 47), at most 0.5 V
# beyond the supply (page 46), 15 ns high and low (page 54). Assumed: the capacitance.
DISPLAY_INPUT = Receiver(0.99, 2.31, (-0.5, 3.8), (4e-12, 15e-12), 15e-9)
# SCLS264R 5.1, 5.2 and 5.4. The input may go below -0.5 V while its diode carries less
# than 20 mA (5.1, note 2): behind a track of 60 ohm or more, that is down to -1.7 V. The
# pulse is the one that the LED behind the buffer needs.
BUFFER_INPUT = Receiver(0.8, 2.0, (-1.7, 7.0), (4e-12, 10e-12), 17e-9)
# SK9822-A 8 and 10, at a supply of 5 V. Assumed: the capacitance.
LED_INPUT = Receiver(1.6, 3.4, (-0.3, 5.3), (4e-12, 10e-12), 17e-9)

# A flat cable of 0.5 mm pitch with ground on one side of the clock only (assumed).
DISPLAY_CABLE = Line((90.0, 130.0), DISPLAY_CABLE_LENGTH_MM * 5e-12)

DISPLAY_LINK = ClockLink(
    PI_OUTPUT,
    resistance(Ref.DISPLAY_CLOCK_SERIES),
    (track(DISPLAY_TRACK_MM, TRACK_WIDTH_MM), DISPLAY_CABLE),
    DISPLAY_INPUT,
)
LED_BUFFER_LINK = ClockLink(
    PI_OUTPUT,
    resistance(Ref.LED_CLOCK_HOST_SERIES),
    (track(LED_BUFFER_TRACK_MM, TRACK_WIDTH_MM),),
    BUFFER_INPUT,
)
FIRST_LED_LINK = ClockLink(
    BUFFER_OUTPUT,
    resistance(Ref.LED_CLOCK_TERMINATION),
    (track(FIRST_LED_TRACK_MM, TRACK_WIDTH_MM),),
    LED_INPUT,
)


# --- Simulation --------------------------------------------------------------


def edge_programs(link: ClockLink, hertz: float) -> Iterator[SpiceProgram]:
    """One program for every combination of driver, line and input capacitance.

    Each one demands what the receiver needs: a peak within its rating, no way back
    across a level that was reached, and a long enough pulse. ``latest`` and ``earliest``
    are the times from an edge at the driver until the input has surely, and may already
    have, seen it.
    """
    resistor = link.series_ohms
    drivers = (
        (link.driver.ohms[0] + resistor.minimum, link.driver.edge_seconds[0]),
        (link.driver.ohms[1] + resistor.maximum, link.driver.edge_seconds[1]),
    )
    for (ohms, edge), end, farads in product(drivers, (0, 1), link.receiver.farads):
        yield _edge_program(link, hertz, (ohms, edge), end, farads)


def _edge_program(
    link: ClockLink,
    hertz: float,
    source: tuple[float, float],
    impedance_end: int,
    farads: float,
) -> SpiceProgram:
    ohms, edge = source
    receiver, half = link.receiver, 0.5 / hertz
    # The first pulse settles the line; the second one is measured.
    rise, fall, end = 3 * half, 4 * half, 5 * half
    low, high = receiver.low_volts, receiver.high_volts
    nodes = [f"line{index}" for index in range(len(link.lines))] + ["input"]
    lines = [
        f"T{index} line{index} 0 {nodes[index + 1]} 0 "
        f"Z0={line.ohms[impedance_end]} TD={line.seconds}"
        for index, line in enumerate(link.lines)
    ]
    pulse = f"0 {link.driver.volts} {half} {edge} {edge} {half - edge} {2 * half}"
    program = SpiceProgram(
        f"Edge through {ohms:.0f} ohm in {edge * 1e9:.0f} ns, line impedance "
        f"{'high' if impedance_end else 'low'}, input {farads * 1e12:.0f} pF",
        rows=[
            f"Vdriver driver 0 PULSE({pulse})",
            f"Rsource driver line0 {ohms}",
            *lines,
            f"Cinput input 0 {farads}",
            f".tran 50p {end} 0 50p",
        ],
        controls=[
            "meas tran result_highest max v(input)",
            "meas tran result_lowest min v(input)",
            f"meas tran left_low when v(input)={low} td={rise} rise=1",
            f"meas tran reached_high when v(input)={high} td={rise} rise=1",
            f"meas tran left_high when v(input)={high} td={fall} fall=1",
            f"meas tran reached_low when v(input)={low} td={fall} fall=1",
            f"meas tran result_high_dip min v(input) from=$&reached_high to={fall}",
            f"meas tran result_low_bump max v(input) from=$&reached_low to={end}",
            "let result_pulse = left_high - reached_high",
            f"let result_latest = max(reached_high - {rise}, reached_low - {fall})",
            f"let result_earliest = min(left_low - {rise}, left_high - {fall})",
        ],
    )
    # A level counts as kept if the input stays within 10 mV of it.
    return (
        program.expect("highest", high, receiver.rating_volts[1])
        .expect("lowest", receiver.rating_volts[0], low)
        .expect("high_dip", high - 0.01, receiver.rating_volts[1])
        .expect("low_bump", receiver.rating_volts[0], low + 0.01)
        .expect("pulse", receiver.pulse_seconds, 2 * half)
        .expect("latest", 0, half)
        .expect("earliest", 0, half)
    )
