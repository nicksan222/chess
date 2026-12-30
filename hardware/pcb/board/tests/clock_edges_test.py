"""Clocks to the LEDs arrive clean and data ahead of them, and the screen answers in time.

Simulated in ngspice with 17 drivers from the strongest to the weakest, each with every
combination of the limits of the edge, the tracks, the ribbon, the second resistor and the
input. The input limits come from the ST7796S V1.0, TI SCLS264R and Opsco SK9822 sheets.
`clock_edges.py` and `docs/pcb-assumptions.md`, "Fast lines", list what is assumed and what
the model leaves out. `ribbon_test.py` has the lines from the Pi to the screen.
"""

from dataclasses import replace
from functools import cache

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.spread import Spread
from pcb.board.signals.clock_edges import (
    BUFFER_PIECE_FARADS,
    DISPLAY_ANSWER,
    FIRST_LED_CLOCK,
    FIRST_LED_DATA,
    LED_BUFFER_CLOCK,
    LED_BUFFER_DATA,
    PI_OUTPUT,
    FastLine,
    SecondResistor,
    edge_programs,
    settling_programs,
)
from pcb.board.signals.picture_transfer import arrival_seconds
from pcb.board.signals.ribbon import corners, responses
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.display_connector import DisplayConnectorPin as Pin
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import CLOCK_HZ_MAX
from shared.tests.test_firmware_leds import LEDS, firmware_constant

# The firmware reads the status of the screen at this clock.
DISPLAY_READ_HZ = firmware_constant(
    (LEDS.parent / "display/st7796.rs").read_text(), "READ_HERTZ"
)
# ST7796S V1.0, page 54: an answer is there this long after the clock has fallen.
DISPLAY_ACCESS_SECONDS = 50e-9
# 74LVC245A, Nexperia Rev. 13, table 7, at 3.0 to 3.6 V.
MODULE_BUFFER_SECONDS = 6.3e-9

# SPC/SK9822 Rev 01, page 4.
LED_SETUP_SECONDS = 10e-9
# SCLS264R 5.5, 50 pF: an edge takes from 1 to 8.5 ns. The 1 ns that the sheet gives as the
# difference between two gates only holds for edges of the same direction.
BUFFER_SKEW_SECONDS = 7.5e-9

# The LED lines pass 8 MHz up to the first LED. The chain behind it is meant for the 2 MHz
# of the firmware only, see `led_links_test.py`.
EVERY_LINE = pytest.mark.parametrize(
    ("line", "hertz"),
    [
        (LED_BUFFER_CLOCK, CLOCK_HZ_MAX),
        (LED_BUFFER_DATA, CLOCK_HZ_MAX),
        (FIRST_LED_CLOCK, CLOCK_HZ_MAX),
        (FIRST_LED_DATA, CLOCK_HZ_MAX),
    ],
    ids=[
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
    """Two limits each: for the edge, the track, the second resistor, the copper behind it,
    and the input."""
    assert len(run_all(LED_BUFFER_CLOCK, CLOCK_HZ_MAX)) == 17 * 2**5
    assert len(run_all(FIRST_LED_CLOCK, CLOCK_HZ_MAX)) == 17 * 2**3


def test_an_edge_that_rings_back_is_noticed() -> None:
    unmatched = replace(LED_BUFFER_CLOCK, series_ohms=Spread.exactly(0.1), second=None)
    with pytest.raises(ValueError, match="result_(high|low)_again above"):
        run_all(without_rating(unmatched), CLOCK_HZ_MAX)


@pytest.mark.parametrize("ohms", [33, 56])
def test_a_line_without_its_second_resistor_is_noticed(ohms: float) -> None:
    """Both levels are left again. A larger resistor at the Pi does not help."""
    series = Spread.within(ohms, 0.01)
    alone = replace(LED_BUFFER_CLOCK, series_ohms=series, second=None)
    with pytest.raises(ValueError, match="result_(high|low)_again above"):
        run_all(without_rating(alone), CLOCK_HZ_MAX)


def test_a_clock_that_is_too_fast_is_noticed() -> None:
    with pytest.raises(ValueError, match="result_pulse below"):
        run_all(without_rating(LED_BUFFER_CLOCK), 25e6)


@pytest.mark.parametrize(
    "line", [LED_BUFFER_CLOCK, LED_BUFFER_DATA], ids=["clock", "data"]
)
def test_a_kilohm_in_a_line_of_the_pi_is_noticed(line: FastLine) -> None:
    """The board has 1 kohm in the same package, in the LED enable line.

    Either a level comes too late, or it is never there within the pulse.
    """
    swapped = replace(line, series_ohms=resistance(Ref.LED_ENABLE_SERIES))
    with pytest.raises(ValueError, match="ASSERTION FAILED: result_|out of interval"):
        run_all(swapped, CLOCK_HZ_MAX)


def test_the_first_led_needs_its_resistor() -> None:
    smaller = replace(FIRST_LED_CLOCK, series_ohms=Spread.within(15, 0.01))
    with pytest.raises(ValueError, match="result_highest above"):
        run_all(smaller, CLOCK_HZ_MAX)


# Data changes when the clock falls, and the LEDs read it when the clock rises.
# So of the clock only the rising edge counts here, and of the data both.


def data_delay_seconds(data: FastLine, clock: FastLine, hertz: float) -> float:
    """How much later than the rising clock the data can arrive, for edges sent together."""
    arrives = max(
        max(result["result_high"], result["result_low"])
        for result in run_all(data, hertz)
    )
    rises = min(result["result_left_low"] for result in run_all(clock, hertz))
    return arrives - rises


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


def answer_seconds() -> float:
    """From the falling clock at the Pi until its input has the answer to it for good."""
    clock_seconds = max(
        arrival_seconds(responses(corner), Pin.CLOCK)
        for corner in corners((PI_OUTPUT.ohms[1],))
    )
    return (
        clock_seconds
        + MODULE_BUFFER_SECONDS
        + DISPLAY_ACCESS_SECONDS
        + quiet_after(DISPLAY_ANSWER, 0.5 / DISPLAY_READ_HZ)
    )


def test_the_answer_of_the_screen_is_there_before_the_pi_reads_it() -> None:
    """The screen answers when the clock falls. The Pi reads when it rises."""
    assert answer_seconds() < 0.5 / DISPLAY_READ_HZ


def test_twice_the_clock_leaves_no_time_for_the_answer() -> None:
    assert answer_seconds() > 0.5 / (2 * DISPLAY_READ_HZ)
