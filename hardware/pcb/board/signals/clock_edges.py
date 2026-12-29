"""Simulations of the fast lines, from their driver to the input at the far end.

    driver -- series resistor -- track -- (second resistor -- cable) -- input capacitance

A driver in series with its resistor should match the track. If the two are too small, the
far end rings beyond the rating of the input. If they are too large, the level creeps up
in steps, and a slow or wavy edge can count as two clocks.

The cable of the screen has almost twice the impedance of a track. Without a second resistor
where they meet, a part of every wave turns back there, again and again, and the level steps
back past the limit of the input. Track and second resistor together match the cable, so what
the input sends back mostly ends there. The clock has 56 ohm there: with 33 ohm its level comes
back to within 0.05 V of the limit. The data has 33 ohm, because a larger one makes it later
than a weak Pi can afford. Its own steps are over long before the screen reads it.

The LED buffer is 300 mm away from the Pi. With some drivers the level rests close to a limit
until the wave has been there and back, and the capacitance of the input makes it dip just then.
A second resistor of 1 kohm in front of the input smooths those dips away.

Clocks and data must cross both levels of their input once. The select lines of the screen
have no resistor and ring. They only need to be quiet before the first clock.

The models do not know:

- How strong and how fast the drivers really are. Their sheets state only the weakest
  output, so the strongest output and both edge times are assumptions.
- The tracks on the Pi and inside the display module, and the vias. A few centimetres in
  front of the series resistor are not matched, and add some ringing.
- The pull-ups inside the level shifter of the screen, 40 kohm while a line is low. They
  make the data of the screen up to 1.2 ns later, and it has 0.6 ns to spare. So a Pi 4B at
  the 200 ohm of its data sheet would miss the setup time by 0.5 ns if everything else were
  at its limit too. At the 175 ohm of today's documentation 2.6 ns remain.
- Losses, gaps in the ground plane and the protection diodes of the inputs. The diodes
  would cut the peaks off, so the simulated peaks are too high rather than too low.
  `crosstalk.py` adds what the neighbours do.
- How far apart the Pi puts out the edges of clock and data.
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass, replace
from itertools import product

from pcb.harness.base.spice.render.program import SpiceProgram
from shared.components.display_cable import DISPLAY_CABLE_LENGTH_MM
from shared.electronics.references import ComponentReference as Ref

from ..design_rules import SCREEN_CLOCK_TRACK_MM
from ..power.contract import resistance
from ..power.spread import Spread
from .outer_track import IMPEDANCES, outer_track

# Smallest and largest value.
type Range = tuple[float, float]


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
class SecondResistor:
    """A resistor where a track ends: in front of a cable or of the input itself."""

    ohms: Spread
    # Of the copper behind the resistor. It is far shorter than an edge, so its capacitance is
    # all that counts.
    farads: Range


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
    second: SecondResistor | None = None


def track(length_mm: float, width_mm: float) -> Line:
    """A track on an outer face, one sheet of prepreg away from its ground plane."""
    copper = outer_track(width_mm)
    low, high = IMPEDANCES
    return Line((low * copper.ohms, high * copper.ohms), length_mm * copper.seconds)


# --- The lines of this board --------------------------------------------------
# Width and longest length of their tracks. `strip_wiring_test` holds the plan to these; the
# LED lines keep 20 mm for the last link to the buffer. `routed_lengths_test` holds the
# finished board to all of them.
TRACK_WIDTH_MM = 0.20
DISPLAY_TRACK_MM = 160.0
# Clock and data of the screen, from one resistor to the other. At 0.20 mm their impedance
# would be less than half that of the cable, and the data would come too late.
DISPLAY_CLOCK_TRACK_MM = 145.0
# From the second resistor of these two lines to the contact of the cable. The capacitance is
# that of one via, 0.25 to 0.5 pF (`bus_timing.py`), of the track, 0.3 pF, and of the pads of
# the resistor and the contact, 0.4 pF.
CABLE_PIECE_MM = 3.0
CABLE_PIECE_FARADS = (0.9e-12, 1.2e-12)
LED_BUFFER_TRACK_MM = 320.0
# From the second resistor of the LED lines to the pin of the buffer: 0.2 pF for the track, and
# 0.8 pF for the pads of both.
BUFFER_PIECE_MM = 2.0
BUFFER_PIECE_FARADS = (0.8e-12, 1.2e-12)
FIRST_LED_TRACK_MM = 60.0
FIRST_LED_WIDTH_MM = 0.31


def _held_by_diode(amps: float) -> float:
    """How far a line may drive an input below ground, by what its diode may carry.

    From 0.5 V below ground on, the diode takes the wave that arrives on the track.
    """
    return -0.5 - amps * track(1.0, TRACK_WIDTH_MM).ohms[0]


# The data sheet of the 4B, release 1.1, table 3, allows a loss of 0.4 V at 2 mA, so 200 ohm.
# The Raspberry Pi documentation, GPIO voltage specifications, promises more for every model:
# at least 3.0 V at 2 mA (3B, Zero 2 W) or 2.6 V at 4 mA (4B), so at most 150 or 175 ohm.
# Assumed: the strongest output and the edge times.
PI_OUTPUT = Driver(volts=3.3, ohms=(20.0, 200.0), edge_seconds=(1e-9, 3e-9))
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
# than 20 mA (5.1, note 2). The pulse is the one that the LED behind the buffer needs.
BUFFER_INPUT = Receiver(0.8, 2.0, (_held_by_diode(0.020), 7.0), (4e-12, 10e-12), 17e-9)
# SK9822-A 8 and 10, at a supply of 5 V. Assumed: the capacitance.
LED_INPUT = Receiver(1.6, 3.4, (-0.3, 5.3), (4e-12, 10e-12), 17e-9)
# The Raspberry Pi documentation gives 0.8 and 2.0 V (4B, the strictest model) and 5 pF. It
# gives no rating, so peaks at the Pi are not judged. Assumed: the larger capacitance.
PI_INPUT = Receiver(0.8, 2.0, (-10.0, 10.0), (5e-12, 10e-12), 0.0)

# A flat cable of 0.5 mm pitch with ground on one side of the clock only (assumed).
DISPLAY_CABLE = Line((90.0, 130.0), DISPLAY_CABLE_LENGTH_MM * 5e-12)

_DISPLAY_TRACK = track(DISPLAY_TRACK_MM, TRACK_WIDTH_MM)


def _screen_line(at_pi: Ref, at_cable: Ref) -> FastLine:
    return FastLine(
        PI_OUTPUT,
        resistance(at_pi),
        (track(DISPLAY_CLOCK_TRACK_MM, SCREEN_CLOCK_TRACK_MM), DISPLAY_CABLE),
        SHIFTER_INPUT,
        SecondResistor(resistance(at_cable), CABLE_PIECE_FARADS),
    )


DISPLAY_CLOCK = _screen_line(Ref.DISPLAY_CLOCK_SERIES, Ref.DISPLAY_CLOCK_CABLE_SERIES)
DISPLAY_DATA = _screen_line(Ref.DISPLAY_DATA_SERIES, Ref.DISPLAY_DATA_CABLE_SERIES)
# LCD_CS_N and LCD_DC. The diode of port B may carry 50 mA (SCES642L 5.1, note 2).
DISPLAY_SELECT = FastLine(
    PI_OUTPUT,
    Spread.exactly(0.0),
    (_DISPLAY_TRACK, DISPLAY_CABLE),
    replace(SHIFTER_INPUT, rating_volts=(_held_by_diode(0.050), 6.5)),
)
# LCD_MISO, from the module back to the Pi.
DISPLAY_ANSWER = FastLine(
    SHIFTER_OUTPUT, Spread.exactly(0.0), (DISPLAY_CABLE, _DISPLAY_TRACK), PI_INPUT
)


def _led_buffer_line(at_pi: Ref, at_buffer: Ref) -> FastLine:
    return FastLine(
        PI_OUTPUT,
        resistance(at_pi),
        (track(LED_BUFFER_TRACK_MM, TRACK_WIDTH_MM),),
        BUFFER_INPUT,
        SecondResistor(resistance(at_buffer), BUFFER_PIECE_FARADS),
    )


LED_BUFFER_CLOCK = _led_buffer_line(
    Ref.LED_CLOCK_HOST_SERIES, Ref.LED_CLOCK_BUFFER_SERIES
)
LED_BUFFER_DATA = _led_buffer_line(Ref.LED_DATA_HOST_SERIES, Ref.LED_DATA_BUFFER_SERIES)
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

# How many steps lie between the strongest driver and the weakest. Some drivers between the two
# are worse than both, because their waves add up differently.
DRIVER_STEPS = 16
# The simulator adds a time step wherever the slope of a wave bends by more volts per second
# than this. With its own limit of 1 it follows every trace of an old echo, and a line with
# a capacitor on the way takes minutes. 10 mV per ns changes no result by 1 mV or 3 ps.
WAVE_BEND = 1e7


@dataclass(frozen=True)
class _Combination:
    """One driver with one limit of everything behind it."""

    # Driver and series resistor together.
    ohms: float
    edge_seconds: float
    # One for each track or cable on the way.
    impedances: tuple[float, ...]
    # The second resistor, and the capacitance behind it.
    second: tuple[float, float]
    farads: float

    @property
    def title(self) -> str:
        lines = " and ".join(f"{ohms:.0f}" for ohms in self.impedances)
        return (
            f"Edge through {self.ohms:.0f} ohm in {self.edge_seconds * 1e9:.0f} ns, "
            f"line of {lines} ohm, second resistor {self.second[0]:.1f} ohm, "
            f"input {self.farads * 1e12:.1f} pF"
        )


def _combinations(line: FastLine) -> Iterator[_Combination]:
    """Every step of the driver with both limits of everything else, each on its own."""
    strongest = line.driver.ohms[0] + line.series_ohms.minimum
    weakest = line.driver.ohms[1] + line.series_ohms.maximum
    ratio = weakest / strongest
    drivers = [
        strongest * math.pow(ratio, step / DRIVER_STEPS)
        for step in range(DRIVER_STEPS + 1)
    ]
    second = [(0.0, 0.0)]
    if line.second is not None:
        ohms = line.second.ohms
        second = list(product((ohms.minimum, ohms.maximum), line.second.farads))
    for values in product(
        drivers,
        line.driver.edge_seconds,
        product(*(part.ohms for part in line.lines)),
        second,
        line.receiver.farads,
    ):
        yield _Combination(*values)


def _netlist(
    line: FastLine, case: _Combination, half_seconds: float, end_seconds: float
) -> list[str]:
    """A driver that starts low and changes over after every half period."""
    edge = case.edge_seconds
    starts = [f"line{index}" for index in range(len(line.lines))]
    ends = [*starts[1:], "input"]
    second: list[str] = []
    if line.second is not None:
        ohms, farads = case.second
        second = [f"Rsecond joint {ends[0]} {ohms}", f"Csecond {ends[0]} 0 {farads}"]
        ends[0] = "joint"
    pulse = (
        f"0 {line.driver.volts} {half_seconds} {edge} {edge} "
        f"{half_seconds - edge} {2 * half_seconds}"
    )
    return [
        f"Vdriver driver 0 PULSE({pulse})",
        f"Rsource driver line0 {case.ohms}",
        *(
            f"T{index} {start} 0 {end} 0 Z0={ohms} TD={part.seconds} ABS={WAVE_BEND}"
            for index, (part, ohms, start, end) in enumerate(
                zip(line.lines, case.impedances, starts, ends, strict=True)
            )
        ),
        *second,
        f"Cinput input 0 {case.farads}",
        f".tran 50p {end_seconds} 0 50p",
    ]


def edge_programs(line: FastLine, hertz: float) -> Iterator[SpiceProgram]:
    """One program for every combination of driver, line and input capacitance.

    Each one demands what the receiver needs: a peak within its rating, no way back
    across a level that was reached, and a long enough pulse. ``high_again`` and
    ``low_again`` are the times from the first to the last crossing of a level.
    ``high`` and ``low`` are the times from an edge at the driver until the input surely sees
    the new level, ``left_low`` and ``left_high`` until it may no longer see the old one.
    """
    return (_edge_program(line, case, hertz) for case in _combinations(line))


def _edge_program(line: FastLine, case: _Combination, hertz: float) -> SpiceProgram:
    receiver, half = line.receiver, 0.5 / hertz
    # The first pulse settles the line; the second one is measured.
    rise, fall, end = 3 * half, 4 * half, 5 * half
    low, high = receiver.low_volts, receiver.high_volts
    program = SpiceProgram(
        case.title,
        rows=_netlist(line, case, half, end),
        controls=[
            "meas tran result_highest max v(input)",
            "meas tran result_lowest min v(input)",
            f"meas tran out_of_low when v(input)={low} td={rise} rise=1",
            f"meas tran reached_high when v(input)={high} td={rise} rise=1",
            f"meas tran out_of_high when v(input)={high} td={fall} fall=1",
            f"meas tran reached_low when v(input)={low} td={fall} fall=1",
            f"meas tran stayed_high when v(input)={high} cross=last from=0 to={fall}",
            f"meas tran stayed_low when v(input)={low} cross=last",
            "let result_high_again = stayed_high - reached_high",
            "let result_low_again = stayed_low - reached_low",
            "let result_pulse = out_of_high - reached_high",
            f"let result_high = reached_high - {rise}",
            f"let result_low = reached_low - {fall}",
            f"let result_left_low = out_of_low - {rise}",
            f"let result_left_high = out_of_high - {fall}",
        ],
    )
    return (
        program.expect("highest", high, receiver.rating_volts[1])
        .expect("lowest", receiver.rating_volts[0], low)
        .expect("high_again", 0, 0)
        .expect("low_again", 0, 0)
        .expect("pulse", receiver.pulse_seconds, 2 * half)
        .expect("high", 0, half)
        .expect("low", 0, half)
        .expect("left_low", 0, half)
        .expect("left_high", 0, half)
    )


def settling_programs(line: FastLine, most_seconds: float) -> Iterator[SpiceProgram]:
    """The same combinations for a line that may ring, but only for so long.

    ``high`` and ``low`` are the times from an edge at the driver until the input leaves
    the new level for the last time.
    """
    receiver = line.receiver
    low, high = receiver.low_volts, receiver.high_volts
    # Long enough for every reflection on a line of this board to die out.
    half = 200e-9
    rise, fall, end = half, 2 * half, 3 * half
    for case in _combinations(line):
        program = SpiceProgram(
            case.title,
            rows=_netlist(line, case, half, end),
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
