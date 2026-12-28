"""Simulations of the fast lines, from their driver to the input at the far end.

    driver -- series resistor -- track -- (cable) -- input capacitance

A driver in series with its resistor should match the track. If the two are too small, the
far end rings beyond the rating of the input. If they are too large, the level creeps up
in steps, and a slow or wavy edge can count as two clocks.

Clocks and data must cross both levels of their input once. The select lines of the screen
have no resistor and ring. They only need to be quiet before the first clock.

The models do not know:

- How strong and how fast the drivers really are. Their sheets state only the weakest
  output, so the strongest output and both edge times are assumptions.
- The tracks on the Pi and inside the display module, and the vias. A few centimetres in
  front of the series resistor are not matched, and add some ringing.
- Losses, gaps in the ground plane and the protection diodes of the inputs. The diodes
  would cut the peaks off, so the simulated peaks are too high rather than too low.
  `crosstalk.py` adds what the neighbours do.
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

from ..power.contract import resistance
from ..power.spread import Spread
from ..stackup import OUTER_DIELECTRIC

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
    # The shortest pulse that it accepts.
    pulse_seconds: float


@dataclass(frozen=True)
class FastLine:
    """One line from its driver to the input that listens to it."""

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


# --- The lines of this board --------------------------------------------------
# Width and longest length of their tracks. `strip_wiring_test` holds the plan to these; the
# LED lines keep 20 mm for the last link to the buffer. `routed_lengths_test` holds the
# finished board to all of them.
TRACK_WIDTH_MM = 0.20
DISPLAY_TRACK_MM = 160.0
LED_BUFFER_TRACK_MM = 320.0
FIRST_LED_TRACK_MM = 60.0
FIRST_LED_WIDTH_MM = 0.31

# Raspberry Pi documentation, GPIO voltage specifications at the default drive strength:
# at least 3.0 V at 2 mA (3B, Zero 2 W) or 2.6 V at 4 mA (4B), so at most 150 or 175 ohm.
# The data sheet of the 4B, release 1.1, table 3, allows a loss of 0.4 V at 2 mA, so 200 ohm.
# `docs/pcb-assumptions.md` says what would fail then. Assumed: the strongest output and the
# edge times.
PI_OUTPUT = Driver(volts=3.3, ohms=(20.0, 175.0), edge_seconds=(1e-9, 3e-9))
# SCLS264R 5.4: from 4.4 V without a load to 3.8 V at 8 mA, so at most 75 ohm. Assumed:
# the strongest output and the edge times.
BUFFER_OUTPUT = Driver(volts=5.0, ohms=(15.0, 75.0), edge_seconds=(1e-9, 3e-9))
# Assumed as a whole: the level shifter of the screen drives like the Pi.
SHIFTER_OUTPUT = PI_OUTPUT

# The cable ends at U1 of the module, a level shifter TXS0108E (Waveshare's schematic), and
# not at the ST7796S behind it. TI SCES642L, port B at 3.3 V: 0.15 V and 0.4 V below the
# supply (5.3), -0.5 to 6.5 V (5.1), 5.5 pF (5.5), 10 ns (5.9). Assumed: up to 15 pF
# together with the connector and the tracks of the module.
SHIFTER_INPUT = Receiver(0.15, 3.3 - 0.4, (-0.5, 6.5), (5.5e-12, 15e-12), 10e-9)
# SCLS264R 5.1, 5.2 and 5.4. The input may go below -0.5 V while its diode carries less
# than 20 mA (5.1, note 2): behind a track of 60 ohm or more, that is down to -1.7 V. The
# pulse is the one that the LED behind the buffer needs.
BUFFER_INPUT = Receiver(0.8, 2.0, (-1.7, 7.0), (4e-12, 10e-12), 17e-9)
# SK9822-A 8 and 10, at a supply of 5 V. Assumed: the capacitance.
LED_INPUT = Receiver(1.6, 3.4, (-0.3, 5.3), (4e-12, 10e-12), 17e-9)
# The Raspberry Pi documentation gives 0.8 and 2.0 V (4B, the strictest model) and 5 pF. It
# gives no rating, so peaks at the Pi are not judged. Assumed: the larger capacitance.
PI_INPUT = Receiver(0.8, 2.0, (-10.0, 10.0), (5e-12, 10e-12), 0.0)

# A flat cable of 0.5 mm pitch with ground on one side of the clock only (assumed).
DISPLAY_CABLE = Line((90.0, 130.0), DISPLAY_CABLE_LENGTH_MM * 5e-12)

_DISPLAY_TRACK = track(DISPLAY_TRACK_MM, TRACK_WIDTH_MM)
DISPLAY_CLOCK = FastLine(
    PI_OUTPUT,
    resistance(Ref.DISPLAY_CLOCK_SERIES),
    (_DISPLAY_TRACK, DISPLAY_CABLE),
    SHIFTER_INPUT,
)
DISPLAY_DATA = replace(DISPLAY_CLOCK, series_ohms=resistance(Ref.DISPLAY_DATA_SERIES))
# LCD_CS_N and LCD_DC. The diode of port B may carry 50 mA (SCES642L 5.1, note 2), so with
# the 60 ohm from above these lines may go down to -3.5 V.
DISPLAY_SELECT = replace(
    DISPLAY_CLOCK,
    series_ohms=Spread.exactly(0.0),
    receiver=replace(SHIFTER_INPUT, rating_volts=(-3.5, 6.5)),
)
# LCD_MISO, from the module back to the Pi.
DISPLAY_ANSWER = FastLine(
    SHIFTER_OUTPUT, Spread.exactly(0.0), (DISPLAY_CABLE, _DISPLAY_TRACK), PI_INPUT
)
LED_BUFFER_CLOCK = FastLine(
    PI_OUTPUT,
    resistance(Ref.LED_CLOCK_HOST_SERIES),
    (track(LED_BUFFER_TRACK_MM, TRACK_WIDTH_MM),),
    BUFFER_INPUT,
)
LED_BUFFER_DATA = replace(
    LED_BUFFER_CLOCK, series_ohms=resistance(Ref.LED_DATA_HOST_SERIES)
)
FIRST_LED_CLOCK = FastLine(
    BUFFER_OUTPUT,
    resistance(Ref.LED_CLOCK_TERMINATION),
    (track(FIRST_LED_TRACK_MM, FIRST_LED_WIDTH_MM),),
    LED_INPUT,
)
FIRST_LED_DATA = replace(
    FIRST_LED_CLOCK, series_ohms=resistance(Ref.LED_DATA_TERMINATION)
)


# --- Simulation --------------------------------------------------------------


@dataclass(frozen=True)
class _Corner:
    """One combination of the limits of a line. ``ohms`` is driver plus resistor."""

    ohms: float
    edge_seconds: float
    impedance_end: int
    farads: float

    @property
    def title(self) -> str:
        return (
            f"Edge through {self.ohms:.0f} ohm in {self.edge_seconds * 1e9:.0f} ns, line "
            f"impedance {'high' if self.impedance_end else 'low'}, "
            f"input {self.farads * 1e12:.1f} pF"
        )


def _corners(line: FastLine) -> Iterator[_Corner]:
    resistor = line.series_ohms
    drivers = (
        (line.driver.ohms[0] + resistor.minimum, line.driver.edge_seconds[0]),
        (line.driver.ohms[1] + resistor.maximum, line.driver.edge_seconds[1]),
    )
    for (ohms, edge), end, farads in product(drivers, (0, 1), line.receiver.farads):
        yield _Corner(ohms, edge, end, farads)


def _netlist(
    line: FastLine, corner: _Corner, half_seconds: float, end_seconds: float
) -> list[str]:
    """A driver that starts low and changes over after every half period."""
    edge = corner.edge_seconds
    nodes = [f"line{index}" for index in range(len(line.lines))] + ["input"]
    pulse = (
        f"0 {line.driver.volts} {half_seconds} {edge} {edge} "
        f"{half_seconds - edge} {2 * half_seconds}"
    )
    return [
        f"Vdriver driver 0 PULSE({pulse})",
        f"Rsource driver line0 {corner.ohms}",
        *(
            f"T{index} line{index} 0 {nodes[index + 1]} 0 "
            f"Z0={part.ohms[corner.impedance_end]} TD={part.seconds}"
            for index, part in enumerate(line.lines)
        ),
        f"Cinput input 0 {corner.farads}",
        f".tran 50p {end_seconds} 0 50p",
    ]


def edge_programs(line: FastLine, hertz: float) -> Iterator[SpiceProgram]:
    """One program for every combination of driver, line and input capacitance.

    Each one demands what the receiver needs: a peak within its rating, no way back
    across a level that was reached, and a long enough pulse. ``latest`` and ``earliest``
    are the times from an edge at the driver until the input has surely, and may already
    have, seen it.
    """
    receiver, half = line.receiver, 0.5 / hertz
    # The first pulse settles the line; the second one is measured.
    rise, fall, end = 3 * half, 4 * half, 5 * half
    low, high = receiver.low_volts, receiver.high_volts
    for corner in _corners(line):
        program = SpiceProgram(
            corner.title,
            rows=_netlist(line, corner, half, end),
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
        yield (
            program.expect("highest", high, receiver.rating_volts[1])
            .expect("lowest", receiver.rating_volts[0], low)
            .expect("high_dip", high - 0.01, receiver.rating_volts[1])
            .expect("low_bump", receiver.rating_volts[0], low + 0.01)
            .expect("pulse", receiver.pulse_seconds, 2 * half)
            .expect("latest", 0, half)
            .expect("earliest", 0, half)
        )


def settling_programs(line: FastLine, most_seconds: float) -> Iterator[SpiceProgram]:
    """One program for every corner of a line that may ring, but only for so long.

    ``high`` and ``low`` are the times from an edge at the driver until the input leaves
    the new level for the last time.
    """
    receiver = line.receiver
    low, high = receiver.low_volts, receiver.high_volts
    # Long enough for every reflection on a line of this board to die out.
    half = 200e-9
    rise, fall, end = half, 2 * half, 3 * half
    for corner in _corners(line):
        program = SpiceProgram(
            corner.title,
            rows=_netlist(line, corner, half, end),
            controls=[
                "meas tran result_highest max v(input)",
                "meas tran result_lowest min v(input)",
                f"meas tran quiet_high when v(input)={high} cross=last from=0 to={fall}",
                f"meas tran quiet_low when v(input)={low} cross=last",
                f"let result_high = quiet_high - {rise}",
                f"let result_low = quiet_low - {fall}",
            ],
        )
        yield (
            program.expect("highest", high, receiver.rating_volts[1])
            .expect("lowest", receiver.rating_volts[0], low)
            .expect("high", 0, most_seconds)
            .expect("low", 0, most_seconds)
        )
