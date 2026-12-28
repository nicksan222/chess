"""Clocks to the screen and the LEDs must arrive clean, and data ahead of its clock.

Simulated in ngspice at every combination of strong or weak driver, track and input. The
input limits come from the TI TXS0108E, ST7796S V1.0, TI SCLS264R and Opsco SK9822-A
sheets; `clock_edges.py` lists what the model leaves out.
"""

from dataclasses import replace
from functools import cache
from math import ceil

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.spread import Spread
from pcb.board.signals.clock_edges import (
    DISPLAY_ANSWER,
    DISPLAY_CLOCK,
    DISPLAY_DATA,
    DISPLAY_SELECT,
    FIRST_LED_CLOCK,
    FIRST_LED_DATA,
    LED_BUFFER_CLOCK,
    LED_BUFFER_DATA,
    FastLine,
    edge_programs,
    settling_programs,
    track,
)
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import CLOCK_HZ_MAX
from shared.tests.test_firmware_leds import LEDS, firmware_constant

# What the firmware asks for; the screen's own limit is 15.15 MHz.
_DISPLAY_DRIVER = (LEDS.parent / "display/st7796.rs").read_text()
DISPLAY_CLOCK_HZ = firmware_constant(_DISPLAY_DRIVER, "WRITE_HERTZ")
# What the Pi makes of it: its core clock, which the serial console holds at 250 MHz,
# divided by an even number (BCM2835 ARM Peripherals, SPI register CLK).
PI_DISPLAY_CLOCK_HZ = 250e6 / (2 * ceil(250e6 / DISPLAY_CLOCK_HZ / 2))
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

# The LED lines pass 10 MHz up to the first LED. The chain behind it is meant for the 2 MHz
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
    results = tuple(map(run_program, edge_programs(line, hertz)))
    assert len(results) == 8
    return results


def without_rating(line: FastLine) -> FastLine:
    """Only levels and timing: an input that survives any peak."""
    return replace(line, receiver=replace(line.receiver, rating_volts=(-10.0, 10.0)))


@EVERY_LINE
def test_every_edge_is_seen_once_within_the_rating_of_the_input(
    line: FastLine, hertz: float
) -> None:
    run_all(line, hertz)


def test_an_edge_that_rings_back_is_noticed() -> None:
    unmatched = replace(DISPLAY_CLOCK, series_ohms=Spread.exactly(0.1))
    with pytest.raises(ValueError, match="result_(high_dip below|low_bump above)"):
        run_all(without_rating(unmatched), DISPLAY_CLOCK_HZ)


def test_a_clock_that_is_too_fast_is_noticed() -> None:
    with pytest.raises(ValueError, match="result_pulse below"):
        run_all(without_rating(DISPLAY_CLOCK), 3 * DISPLAY_CLOCK_HZ)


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
    """The board has 1 kohm in the same package, in the LED enable line."""
    swapped = replace(line, series_ohms=resistance(Ref.LED_ENABLE_SERIES))
    with pytest.raises(ValueError, match="ASSERTION FAILED: result_"):
        run_all(swapped, hertz)


@pytest.mark.parametrize(
    ("line", "hertz"),
    [(DISPLAY_CLOCK, DISPLAY_CLOCK_HZ), (FIRST_LED_CLOCK, CLOCK_HZ_MAX)],
    ids=["screen", "first LED"],
)
def test_the_screen_and_the_first_led_need_the_larger_resistor(
    line: FastLine, hertz: float
) -> None:
    smaller = replace(line, series_ohms=Spread.within(33, 0.01))
    with pytest.raises(ValueError, match="ASSERTION FAILED: result_"):
        run_all(smaller, hertz)


def latest(line: FastLine, hertz: float) -> float:
    return max(result["result_latest"] for result in run_all(line, hertz))


def earliest(line: FastLine, hertz: float) -> float:
    return min(result["result_earliest"] for result in run_all(line, hertz))


def lead(
    first: FastLine, second: FastLine, hertz: float, skew_seconds: float = 0.0
) -> float:
    """How far an edge on one line stays ahead of one that follows half a period later."""
    late, early = latest(first, hertz), earliest(second, hertz)
    return 0.5 / hertz - late + early - skew_seconds


def display_setup_seconds(data: FastLine, hertz: float) -> float:
    """Data changes when the clock falls and is read when it rises."""
    return lead(data, DISPLAY_CLOCK, hertz, SHIFTER_SKEW_SECONDS)


def test_display_data_arrives_before_its_clock_and_stays_long_enough() -> None:
    setup = display_setup_seconds(DISPLAY_DATA, PI_DISPLAY_CLOCK_HZ)
    assert setup > DISPLAY_SETUP_SECONDS
    hold = lead(DISPLAY_CLOCK, DISPLAY_DATA, PI_DISPLAY_CLOCK_HZ, SHIFTER_SKEW_SECONDS)
    assert hold > DISPLAY_HOLD_SECONDS


def test_the_screen_needs_the_clock_that_the_pi_makes_of_15_megahertz() -> None:
    """At a true 15 MHz the level shifter leaves less than the screen asks for."""
    setup = display_setup_seconds(DISPLAY_DATA, DISPLAY_CLOCK_HZ)
    assert 8e-9 < setup < DISPLAY_SETUP_SECONDS


def test_led_data_arrives_before_its_clock() -> None:
    half_period = 0.5 / CLOCK_HZ_MAX
    to_buffer = lead(LED_BUFFER_DATA, LED_BUFFER_CLOCK, CLOCK_HZ_MAX)
    to_led = lead(FIRST_LED_DATA, FIRST_LED_CLOCK, CLOCK_HZ_MAX)
    lost = (half_period - to_buffer) + (half_period - to_led) + BUFFER_SKEW_SECONDS
    assert half_period - lost > LED_SETUP_SECONDS


def quiet_after(line: FastLine, most_seconds: float) -> float:
    """The longest time that an edge needs until its level is there for good."""
    results = [
        run_program(program) for program in settling_programs(line, most_seconds)
    ]
    assert len(results) == 8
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
    needed = (
        latest(DISPLAY_CLOCK, DISPLAY_READ_HZ)
        + SHIFTER_TO_SCREEN_SECONDS
        + DISPLAY_ACCESS_SECONDS
        + SHIFTER_TO_PI_SECONDS
        + quiet_after(DISPLAY_ANSWER, 0.5 / DISPLAY_READ_HZ)
    )
    assert 0.5 / DISPLAY_CLOCK_HZ < needed < 0.5 / DISPLAY_READ_HZ


def test_the_track_impedance_is_that_of_the_usual_estimate() -> None:
    # IPC-2141 for a 0.2 mm track of 35 um copper, 0.2104 mm above ground: 67 ohm.
    low, high = track(100, 0.2).ohms
    assert low < 67 < high
    # Half the speed of light and a little more, as on any FR-4 board.
    assert round(track(100, 0.2).seconds * 1e12) in range(520, 600)
