"""The Pi and the farthest LED must keep their voltage at the supply's low corners.

Calculated with every resistance at its limit. The expected figures are the voltage table
in section 3 of the hardware data sheet, in millivolts.
"""

import pytest

from pcb.board.power.led_supply import led_frame_amps
from pcb.board.power.supply import (
    LOW_AT_PLUG,
    LOW_BEHIND_CABLE,
    LOWEST_27W,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PI_3B_PEAK_AMPS,
    PI_3B_TYPICAL_AMPS,
    PI_4B_PEAK_AMPS,
    PI_LIMITED_AMPS,
    PI_WARNING_TOLERANCE,
    PI_WARNING_VOLTS,
    RailVoltages,
    SupplyCase,
    rail_voltages,
)
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX, SUPPLY_MIN_VOLTS

LOADS = (PI_LIMITED_AMPS, PI_3B_TYPICAL_AMPS, PI_3B_PEAK_AMPS, PI_4B_PEAK_AMPS)
# Millivolts at the Pi and at the farthest LED, one pair for each load.
DATA_SHEET = (
    (NOMINAL, ((4890, 4859), (4950, 4908), (4790, 4775), (4805, 4788))),
    (LOW_AT_PLUG, ((4723, 4692), (4759, 4718), (4663, 4649), (4672, 4655))),
    (LOW_BEHIND_CABLE, ((4635, 4604), (4695, 4653), (4535, 4520), (4550, 4533))),
    (LOWEST_BEHIND_CABLE, ((4533, 4502), (4593, 4551), (4433, 4418), (4448, 4431))),
    (LOWEST_27W, ((4566, 4534), (4617, 4575), (4480, 4465), (4493, 4476))),
)


@pytest.mark.parametrize(
    ("case", "pi_amps", "expected"),
    [
        (case, pi_amps, expected)
        for case, row in DATA_SHEET
        for pi_amps, expected in zip(LOADS, row, strict=True)
    ],
)
def test_the_voltages_are_those_of_the_data_sheet(
    case: SupplyCase, pi_amps: float, expected: tuple[int, int]
) -> None:
    rails = rail_voltages(case, pi_amps, led_frame_amps(3))
    assert (round(rails.pi * 1000), round(rails.farthest_led * 1000)) == expected


def test_the_limited_pi_and_the_leds_work_at_the_lowest_supply() -> None:
    rails = rail_voltages(LOWEST_BEHIND_CABLE, PI_LIMITED_AMPS, LED_FRAME_AMPS_MAX)
    assert rails.farthest_led > SUPPLY_MIN_VOLTS
    # Twice the LED current takes the buffer and the LEDs below their minimum.
    overdriven = rail_voltages(
        LOWEST_BEHIND_CABLE, PI_LIMITED_AMPS, 2 * LED_FRAME_AMPS_MAX
    )
    assert overdriven.farthest_led < SUPPLY_MIN_VOLTS


def test_an_unlimited_pi_takes_the_leds_below_their_minimum() -> None:
    # Why the firmware image holds the processor clock down.
    rails = rail_voltages(LOWEST_BEHIND_CABLE, PI_3B_PEAK_AMPS, LED_FRAME_AMPS_MAX)
    assert rails.farthest_led < SUPPLY_MIN_VOLTS


def warned_in_time(rails: RailVoltages, warning_volts: float) -> bool:
    """The firmware dims the LEDs on the Pi's warning, so it has to come first."""
    return rails.pi < warning_volts or rails.farthest_led > SUPPLY_MIN_VOLTS


@pytest.mark.parametrize("case", [case for case, _ in DATA_SHEET])
@pytest.mark.parametrize("pi_amps", LOADS)
def test_the_pi_warns_before_the_leds_fail(case: SupplyCase, pi_amps: float) -> None:
    rails = rail_voltages(case, pi_amps, LED_FRAME_AMPS_MAX)
    assert warned_in_time(rails, PI_WARNING_VOLTS)


def test_a_detector_at_its_lower_limit_warns_too_late() -> None:
    # An open risk: only the bench can tell where the detector of a given Pi trips.
    rails = rail_voltages(LOWEST_BEHIND_CABLE, PI_3B_PEAK_AMPS, LED_FRAME_AMPS_MAX)
    lowest_warning = PI_WARNING_VOLTS * (1 - PI_WARNING_TOLERANCE)
    assert not warned_in_time(rails, lowest_warning)
