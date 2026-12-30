"""The Pi and the farthest LED must keep their voltage at the supply's low corners.

Calculated with every resistance at its limit. The voltages themselves are in `docs/power.md`.
"""

import pytest

from pcb.board.power.supply import (
    LOW_CASES,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PI_3B_PEAK_AMPS,
    PI_3B_TYPICAL_AMPS,
    PI_4B_PEAK_AMPS,
    PI_5_COOLED_AMPS,
    PI_5_IDLE_AMPS,
    PI_5_PEAK_AMPS,
    PI_LIMITED_AMPS,
    PI_WARNING_TOLERANCE,
    PI_WARNING_VOLTS,
    RailVoltages,
    SupplyCase,
    rail_voltages,
)
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX, SUPPLY_MIN_VOLTS

LOADS = (
    PI_LIMITED_AMPS,
    PI_3B_TYPICAL_AMPS,
    PI_3B_PEAK_AMPS,
    PI_4B_PEAK_AMPS,
    PI_5_IDLE_AMPS,
    PI_5_COOLED_AMPS,
    PI_5_PEAK_AMPS,
)


def test_the_limited_pi_and_the_leds_work_at_the_lowest_supply() -> None:
    rails = rail_voltages(LOWEST_BEHIND_CABLE, PI_LIMITED_AMPS, LED_FRAME_AMPS_MAX)
    assert rails.farthest_led > SUPPLY_MIN_VOLTS
    # Twice the LED current takes the buffer and the LEDs below their minimum.
    overdriven = rail_voltages(
        LOWEST_BEHIND_CABLE, PI_LIMITED_AMPS, 2 * LED_FRAME_AMPS_MAX
    )
    assert overdriven.farthest_led < SUPPLY_MIN_VOLTS


def test_the_pi_and_the_leds_lower_each_other() -> None:
    """They share the supply up to the input switch, and some of the copper behind it."""
    dark = rail_voltages(NOMINAL, PI_LIMITED_AMPS, 0.0)
    without_pi_change = NOMINAL.ohms_to_five_volts * LED_FRAME_AMPS_MAX
    bright = rail_voltages(NOMINAL, PI_LIMITED_AMPS, LED_FRAME_AMPS_MAX)
    assert dark.pi - bright.pi > without_pi_change
    more = rail_voltages(NOMINAL, PI_LIMITED_AMPS + 1, LED_FRAME_AMPS_MAX)
    assert bright.farthest_led - more.farthest_led > NOMINAL.ohms_to_five_volts


def test_an_unlimited_pi_takes_the_leds_below_their_minimum() -> None:
    # Why the firmware image holds the processor clock down.
    rails = rail_voltages(LOWEST_BEHIND_CABLE, PI_3B_PEAK_AMPS, LED_FRAME_AMPS_MAX)
    assert rails.farthest_led < SUPPLY_MIN_VOLTS


def warned_in_time(rails: RailVoltages, warning_volts: float) -> bool:
    """The firmware dims the LEDs on the Pi's warning, so it has to come first."""
    return rails.pi < warning_volts or rails.farthest_led > SUPPLY_MIN_VOLTS


@pytest.mark.parametrize("case", LOW_CASES)
@pytest.mark.parametrize("pi_amps", LOADS)
def test_the_pi_warns_before_the_leds_fail(case: SupplyCase, pi_amps: float) -> None:
    rails = rail_voltages(case, pi_amps, LED_FRAME_AMPS_MAX)
    assert warned_in_time(rails, PI_WARNING_VOLTS)


def test_a_detector_at_its_lower_limit_warns_too_late() -> None:
    # An open risk: only the bench can tell where the detector of a given Pi trips.
    rails = rail_voltages(LOWEST_BEHIND_CABLE, PI_3B_PEAK_AMPS, LED_FRAME_AMPS_MAX)
    lowest_warning = PI_WARNING_VOLTS * (1 - PI_WARNING_TOLERANCE)
    assert not warned_in_time(rails, lowest_warning)
