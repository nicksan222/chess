"""Clocks to the screen and the LEDs must arrive clean, and data ahead of its clock.

Simulated in ngspice at every combination of strong or weak driver, track and input. The
input limits come from the ST7796S V1.0, TI SCLS264R and the Opsco SK9822-A sheets;
`clock_edges.py` lists what the model leaves out.
"""

from dataclasses import replace

import pytest

from pcb.board.clock_edges import (
    DISPLAY_LINK,
    FIRST_LED_LINK,
    LED_BUFFER_LINK,
    ClockLink,
    edge_programs,
    track,
)
from pcb.board.power.spread import Spread
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.sk9822 import CLOCK_HZ_MAX

# What the firmware asks for. The Pi rounds it down; the screen's own limit is 15.15 MHz.
DISPLAY_CLOCK_HZ = 15e6
# Data must be there this long before the clock rises: ST7796S V1.0 page 54, SK9822-A 10.
DISPLAY_SETUP_SECONDS = 10e-9
LED_SETUP_SECONDS = 10e-9
# SCLS264R 5.5, 50 pF: an edge takes from 1 to 8.5 ns. The 1 ns that the sheet gives as the
# difference between two gates only holds for edges of the same direction.
BUFFER_SKEW_SECONDS = 7.5e-9

# The other approved resistor of nearly the same value.
FIFTY_SIX_OHMS = Spread.within(56, 0.01)


def run_all(link: ClockLink, hertz: float) -> list[dict[str, float]]:
    return [run_program(program) for program in edge_programs(link, hertz)]


def without_rating(link: ClockLink) -> ClockLink:
    """Only levels and timing: an input that survives any peak."""
    return replace(link, receiver=replace(link.receiver, rating_volts=(-10.0, 10.0)))


@pytest.mark.parametrize(
    ("link", "hertz"),
    [
        (DISPLAY_LINK, DISPLAY_CLOCK_HZ),
        (LED_BUFFER_LINK, CLOCK_HZ_MAX),
        (FIRST_LED_LINK, CLOCK_HZ_MAX),
    ],
    ids=["screen", "LED buffer", "first LED"],
)
def test_every_edge_is_seen_once_in_every_corner(link: ClockLink, hertz: float) -> None:
    assert len(run_all(without_rating(link), hertz)) == 8


def test_an_edge_that_rings_back_is_noticed() -> None:
    unmatched = replace(DISPLAY_LINK, series_ohms=Spread.exactly(0.1))
    with pytest.raises(ValueError, match="result_(high_dip below|low_bump above)"):
        run_all(without_rating(unmatched), DISPLAY_CLOCK_HZ)


def test_a_clock_that_is_too_fast_is_noticed() -> None:
    with pytest.raises(ValueError, match="result_pulse below"):
        run_all(without_rating(DISPLAY_LINK), 2 * DISPLAY_CLOCK_HZ)


@pytest.mark.parametrize(
    "link", [LED_BUFFER_LINK, FIRST_LED_LINK], ids=["LED buffer", "first LED"]
)
def test_the_led_lines_stay_within_the_rating_of_their_inputs(link: ClockLink) -> None:
    run_all(link, CLOCK_HZ_MAX)


def test_the_first_led_needs_the_larger_resistor() -> None:
    link = replace(FIRST_LED_LINK, series_ohms=Spread.within(33, 0.01))
    with pytest.raises(ValueError, match="result_highest above"):
        run_all(link, CLOCK_HZ_MAX)


def test_a_strong_pi_output_may_overdrive_the_screen() -> None:
    # An open risk: with 33 ohm and the assumed strongest output, the peaks pass the
    # rating of the screen. 56 ohm would hold them. Turn this test round with the part.
    with pytest.raises(ValueError, match="result_(highest above|lowest below)"):
        run_all(DISPLAY_LINK, DISPLAY_CLOCK_HZ)
    run_all(replace(DISPLAY_LINK, series_ohms=FIFTY_SIX_OHMS), DISPLAY_CLOCK_HZ)


def setup_seconds(results: list[dict[str, float]], hertz: float) -> float:
    """Data changes when the clock falls and is read when it rises, half a period later."""
    latest_data = max(result["result_latest"] for result in results)
    earliest_clock = min(result["result_earliest"] for result in results)
    return 0.5 / hertz + earliest_clock - latest_data


@pytest.mark.parametrize("ohms", [DISPLAY_LINK.series_ohms, FIFTY_SIX_OHMS])
def test_display_data_arrives_before_its_clock(ohms: Spread) -> None:
    link = without_rating(replace(DISPLAY_LINK, series_ohms=ohms))
    arrivals = run_all(link, DISPLAY_CLOCK_HZ)
    assert setup_seconds(arrivals, DISPLAY_CLOCK_HZ) > DISPLAY_SETUP_SECONDS
    assert setup_seconds(arrivals, 2 * DISPLAY_CLOCK_HZ) < DISPLAY_SETUP_SECONDS


def test_led_data_arrives_before_its_clock() -> None:
    to_buffer = setup_seconds(run_all(LED_BUFFER_LINK, CLOCK_HZ_MAX), CLOCK_HZ_MAX)
    to_led = setup_seconds(run_all(FIRST_LED_LINK, CLOCK_HZ_MAX), CLOCK_HZ_MAX)
    half_period = 0.5 / CLOCK_HZ_MAX
    lost = (half_period - to_buffer) + (half_period - to_led) + BUFFER_SKEW_SECONDS
    assert half_period - lost > LED_SETUP_SECONDS


def test_the_track_impedance_is_that_of_the_usual_estimate() -> None:
    # IPC-2141 for a 0.2 mm track of 35 um copper, 0.2104 mm above ground: 67 ohm.
    low, high = track(100, 0.2).ohms
    assert low < 67 < high
    # Half the speed of light and a little more, as on any FR-4 board.
    assert round(track(100, 0.2).seconds * 1e12) in range(520, 600)
