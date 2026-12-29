"""Clocks to the screen and the LEDs must arrive clean, and data ahead of its clock.

Simulated in ngspice with 17 drivers from the strongest to the weakest, each with every
combination of the limits of the edge, the tracks, the cable, the second resistor and the
input. The input limits come from the TI TXS0108E, ST7796S V1.0, TI SCLS264R and Opsco
SK9822-A sheets. `clock_edges.py` and `docs/pcb-assumptions.md`, "Fast lines", list what is
assumed and what the model leaves out.
"""

from dataclasses import replace
from functools import cache
from math import ceil

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.spread import Spread
from pcb.board.signals.clock_edges import (
    BUFFER_PIECE_FARADS,
    DISPLAY_ANSWER,
    DISPLAY_CLOCK,
    DISPLAY_DATA,
    DISPLAY_SELECT,
    FIRST_LED_CLOCK,
    FIRST_LED_DATA,
    LED_BUFFER_CLOCK,
    LED_BUFFER_DATA,
    FastLine,
    SecondResistor,
    edge_programs,
    settling_programs,
    track,
)
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import CLOCK_HZ_MAX
from shared.tests.test_firmware_leds import LEDS, firmware_constant

_DISPLAY_DRIVER = (LEDS.parent / "display/st7796.rs").read_text()
# The Pi divides its core clock, which the serial console holds at 250 MHz, by an even number
# (BCM2835 ARM Peripherals, SPI register CLK). It takes the next one at or below the clock that
# the firmware asks for.
_CORE_HZ = 250e6
_DIVIDER = 2 * ceil(_CORE_HZ / firmware_constant(_DISPLAY_DRIVER, "WRITE_HERTZ") / 2)
DISPLAY_CLOCK_HZ = _CORE_HZ / _DIVIDER
# The firmware reads the status of the screen at this clock.
DISPLAY_READ_HZ = firmware_constant(_DISPLAY_DRIVER, "READ_HERTZ")

# ST7796S V1.0, page 54: data is there this long before the clock rises and stays as long.
DISPLAY_SETUP_SECONDS = 10e-9
DISPLAY_HOLD_SECONDS = 10e-9
# Same page: select before the first clock, and an answer after the clock has fallen.
DISPLAY_SELECT_SETUP_SECONDS = 15e-9
DISPLAY_ACCESS_SECONDS = 50e-9
# TXS0108E, SCES642L 5.13, at 3.3 V on both sides: the longest delay in both directions, and
# how much two channels differ, plus the difference between a rising and a falling edge.
SHIFTER_TO_SCREEN_SECONDS = 4.2e-9
SHIFTER_TO_PI_SECONDS = 3.9e-9
SHIFTER_SKEW_SECONDS = 1e-9 + (4.2e-9 - 3.8e-9)

# SK9822-A 10.
LED_SETUP_SECONDS = 10e-9
# SCLS264R 5.5, 50 pF: an edge takes from 1 to 8.5 ns. The 1 ns that the sheet gives as the
# difference between two gates only holds for edges of the same direction.
BUFFER_SKEW_SECONDS = 7.5e-9

# The LED lines pass 8 MHz up to the first LED. The chain behind it is meant for the 2 MHz
# of the firmware only, see `led_links_test.py`.
EVERY_LINE = pytest.mark.parametrize(
    ("line", "hertz"),
    [
        (DISPLAY_CLOCK, DISPLAY_CLOCK_HZ),
        (DISPLAY_DATA, DISPLAY_CLOCK_HZ),
        (LED_BUFFER_CLOCK, CLOCK_HZ_MAX),
        (LED_BUFFER_DATA, CLOCK_HZ_MAX),
        (FIRST_LED_CLOCK, CLOCK_HZ_MAX),
        (FIRST_LED_DATA, CLOCK_HZ_MAX),
    ],
    ids=[
        "screen clock",
        "screen data",
        "LED buffer clock",
        "LED buffer data",
        "first LED clock",
        "first LED data",
    ],
)


@cache
def run_all(line: FastLine, hertz: float) -> tuple[dict[str, float], ...]:
    """The first combination that leaves a level or the rating raises an error."""
    return tuple(map(run_program, edge_programs(line, hertz)))


def without_rating(line: FastLine) -> FastLine:
    """Only levels and timing: an input that survives any peak."""
    return replace(line, receiver=replace(line.receiver, rating_volts=(-10.0, 10.0)))


@EVERY_LINE
def test_every_edge_is_seen_once_within_the_rating_of_the_input(
    line: FastLine, hertz: float
) -> None:
    run_all(line, hertz)


def check_slope(line: FastLine) -> None:
    """The LED buffer wants no edge slower than 20 ns per volt (SCLS264R 5.2)."""
    volts = line.receiver.high_volts - line.receiver.low_volts
    seconds = max(
        max(
            result["result_high"] - result["result_left_low"],
            result["result_low"] - result["result_left_high"],
        )
        for result in run_all(line, CLOCK_HZ_MAX)
    )
    if seconds / volts > 20e-9:
        raise ValueError(f"an edge takes {1e9 * seconds / volts:.1f} ns per volt")


def test_the_edges_at_the_led_buffer_are_steep_enough() -> None:
    check_slope(LED_BUFFER_CLOCK)
    check_slope(LED_BUFFER_DATA)


def test_an_edge_that_is_too_slow_for_the_led_buffer_is_noticed() -> None:
    """2.2 kohm would smooth the dips away as well."""
    larger = SecondResistor(Spread.within(2200, 0.01), BUFFER_PIECE_FARADS)
    with pytest.raises(ValueError, match="ns per volt"):
        check_slope(replace(LED_BUFFER_CLOCK, second=larger))


def test_every_line_is_simulated_with_many_drivers() -> None:
    """Two limits each: for the edge, every track or cable, the second resistor, the copper
    behind it, and the input."""
    assert len(run_all(DISPLAY_CLOCK, DISPLAY_CLOCK_HZ)) == 17 * 2**6
    assert len(run_all(LED_BUFFER_CLOCK, CLOCK_HZ_MAX)) == 17 * 2**5
    assert len(run_all(FIRST_LED_CLOCK, CLOCK_HZ_MAX)) == 17 * 2**3


def test_an_edge_that_rings_back_is_noticed() -> None:
    unmatched = replace(DISPLAY_CLOCK, series_ohms=Spread.exactly(0.1), second=None)
    with pytest.raises(ValueError, match="result_(high|low)_again above"):
        run_all(without_rating(unmatched), DISPLAY_CLOCK_HZ)


@pytest.mark.parametrize("ohms", [33, 56])
@pytest.mark.parametrize(
    ("line", "hertz"),
    [(DISPLAY_CLOCK, DISPLAY_CLOCK_HZ), (LED_BUFFER_CLOCK, CLOCK_HZ_MAX)],
    ids=["screen", "LED buffer"],
)
def test_a_line_without_its_second_resistor_is_noticed(
    line: FastLine, hertz: float, ohms: float
) -> None:
    """Both levels are left again. A larger resistor at the Pi does not help."""
    alone = replace(line, series_ohms=Spread.within(ohms, 0.01), second=None)
    with pytest.raises(ValueError, match="result_(high|low)_again above"):
        run_all(without_rating(alone), hertz)


def test_a_clock_that_is_too_fast_is_noticed() -> None:
    with pytest.raises(ValueError, match="result_pulse below"):
        run_all(without_rating(DISPLAY_CLOCK), 45e6)


@pytest.mark.parametrize(
    ("line", "hertz"),
    [
        (DISPLAY_CLOCK, DISPLAY_CLOCK_HZ),
        (DISPLAY_DATA, DISPLAY_CLOCK_HZ),
        (LED_BUFFER_CLOCK, CLOCK_HZ_MAX),
        (LED_BUFFER_DATA, CLOCK_HZ_MAX),
    ],
    ids=["screen clock", "screen data", "LED buffer clock", "LED buffer data"],
)
def test_a_kilohm_in_a_line_of_the_pi_is_noticed(line: FastLine, hertz: float) -> None:
    """The board has 1 kohm in the same package, in the LED enable line.

    Either a level comes too late, or it is never there within the pulse.
    """
    swapped = replace(line, series_ohms=resistance(Ref.LED_ENABLE_SERIES))
    with pytest.raises(ValueError, match="ASSERTION FAILED: result_|out of interval"):
        run_all(swapped, hertz)


def test_the_first_led_needs_its_resistor() -> None:
    smaller = replace(FIRST_LED_CLOCK, series_ohms=Spread.within(15, 0.01))
    with pytest.raises(ValueError, match="result_highest above"):
        run_all(smaller, CLOCK_HZ_MAX)


def test_the_screen_needs_a_resistor_at_the_pi() -> None:
    """Without it the input swings beyond its rating, whatever stands at the cable."""
    bare = replace(DISPLAY_CLOCK, series_ohms=Spread.exactly(0.1))
    with pytest.raises(ValueError, match="result_lowest below"):
        run_all(bare, DISPLAY_CLOCK_HZ)


# Data changes when the clock falls, and the screen and the LEDs read it when the clock rises.
# So of the clock only the rising edge counts here, and of the data both.


def data_delay_seconds(data: FastLine, clock: FastLine, hertz: float) -> float:
    """How much later than the rising clock the data can arrive, for edges sent together."""
    arrives = max(
        max(result["result_high"], result["result_low"])
        for result in run_all(data, hertz)
    )
    rises = min(result["result_left_low"] for result in run_all(clock, hertz))
    return arrives - rises


def clock_delay_seconds(data: FastLine, clock: FastLine, hertz: float) -> float:
    """How much later than a change of the data the rising clock can arrive."""
    changes = min(
        min(result["result_left_low"], result["result_left_high"])
        for result in run_all(data, hertz)
    )
    rises = max(result["result_high"] for result in run_all(clock, hertz))
    return rises - changes


def display_setup_seconds(data: FastLine, hertz: float) -> float:
    delay = data_delay_seconds(data, DISPLAY_CLOCK, DISPLAY_CLOCK_HZ)
    return 0.5 / hertz - delay - SHIFTER_SKEW_SECONDS


def test_display_data_arrives_before_its_clock_and_stays_long_enough() -> None:
    assert display_setup_seconds(DISPLAY_DATA, DISPLAY_CLOCK_HZ) > DISPLAY_SETUP_SECONDS
    delay = clock_delay_seconds(DISPLAY_DATA, DISPLAY_CLOCK, DISPLAY_CLOCK_HZ)
    hold = 0.5 / DISPLAY_CLOCK_HZ - delay - SHIFTER_SKEW_SECONDS
    assert hold > DISPLAY_HOLD_SECONDS


def test_the_next_faster_clock_of_the_pi_is_too_fast_for_the_data() -> None:
    """The screen alone would allow it: its limit is 15.15 MHz."""
    faster_hz = _CORE_HZ / (_DIVIDER - 2)
    assert faster_hz < 15.15e6
    assert display_setup_seconds(DISPLAY_DATA, faster_hz) < DISPLAY_SETUP_SECONDS


def test_the_data_of_the_screen_has_no_time_for_a_larger_resistor() -> None:
    """With 56 ohm at the cable, as the clock has, a weak Pi is too late."""
    larger = replace(DISPLAY_DATA, second=DISPLAY_CLOCK.second)
    assert display_setup_seconds(larger, DISPLAY_CLOCK_HZ) < DISPLAY_SETUP_SECONDS


def led_setup_seconds(hertz: float) -> float:
    to_buffer = data_delay_seconds(LED_BUFFER_DATA, LED_BUFFER_CLOCK, CLOCK_HZ_MAX)
    to_led = data_delay_seconds(FIRST_LED_DATA, FIRST_LED_CLOCK, CLOCK_HZ_MAX)
    return 0.5 / hertz - to_buffer - BUFFER_SKEW_SECONDS - to_led


def test_led_data_arrives_before_its_clock() -> None:
    assert led_setup_seconds(CLOCK_HZ_MAX) > LED_SETUP_SECONDS


def test_an_led_clock_of_10_mhz_is_too_fast_for_the_data() -> None:
    assert led_setup_seconds(10e6) < LED_SETUP_SECONDS


@cache
def quiet_after(line: FastLine, most_seconds: float) -> float:
    """The longest time that an edge needs until its level is there for good."""
    results = map(run_program, settling_programs(line, most_seconds))
    return max(max(result["result_high"], result["result_low"]) for result in results)


def test_the_select_lines_of_the_screen_are_quiet_before_the_first_clock() -> None:
    """Assumed: the Pi moves LCD_CS_N and LCD_DC at least one clock period before it.

    The driver does so in steps of its own, each far longer than a period.
    """
    left = 1 / DISPLAY_CLOCK_HZ - DISPLAY_SELECT_SETUP_SECONDS - SHIFTER_SKEW_SECONDS
    assert quiet_after(DISPLAY_SELECT, left) > 0


def test_a_select_line_without_an_end_to_its_ringing_is_noticed() -> None:
    longer = replace(DISPLAY_SELECT, lines=(track(1000.0, 0.2),))
    with pytest.raises(ValueError, match="result_(high|low) above"):
        quiet_after(longer, 1 / DISPLAY_CLOCK_HZ - DISPLAY_SELECT_SETUP_SECONDS)


def test_a_select_line_needs_the_level_shifter_of_the_module() -> None:
    """The ST7796S alone survives 0.5 V beyond its supply (V1.0, page 46)."""
    bare = replace(DISPLAY_SELECT.receiver, rating_volts=(-0.5, 3.8))
    with pytest.raises(ValueError, match="result_(highest above|lowest below)"):
        quiet_after(replace(DISPLAY_SELECT, receiver=bare), 1 / DISPLAY_CLOCK_HZ)


def test_the_answer_of_the_screen_is_there_before_the_pi_reads_it() -> None:
    """The screen answers when the clock falls. The Pi reads when it rises."""
    clock = run_all(DISPLAY_CLOCK, DISPLAY_READ_HZ)
    needed = (
        max(result["result_low"] for result in clock)
        + SHIFTER_TO_SCREEN_SECONDS
        + DISPLAY_ACCESS_SECONDS
        + SHIFTER_TO_PI_SECONDS
        + quiet_after(DISPLAY_ANSWER, 0.5 / DISPLAY_READ_HZ)
    )
    assert 0.5 / DISPLAY_CLOCK_HZ < needed < 0.5 / DISPLAY_READ_HZ
