"""The ripple of the supply adds to its tolerance at both ends.

The brief of the 15 W supply allows 120 mV between the lowest and the highest point, without a
frequency. The calculation takes slow ripple, which reaches every part in full. Only a
measurement can show how much of it is left on the board.
"""

from dataclasses import replace
from math import isclose

from pcb.board.power.contract import resistance
from pcb.board.power.efuse import overvoltage_window
from pcb.board.power.supply import (
    HIGH_AT_PLUG,
    HIGHEST_AT_PLUG,
    LOW_CASES,
    LOWEST_27W,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PI_LIMITED_AMPS,
    RIPPLE_VOLTS,
    SupplyCase,
    dark_led_volts,
    rail_voltages,
)
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import (
    LED_FRAME_AMPS_MAX,
    SUPPLY_ABSOLUTE_MAX_VOLTS,
    SUPPLY_MIN_VOLTS,
    SUPPLY_RECOMMENDED_MAX_VOLTS,
    WEAK_SUPPLY_FRAME_AMPS_MAX,
)

LOWEST_TRIP_VOLTS = overvoltage_window(
    resistance(Ref.EFUSE_OVERVOLTAGE_TOP), resistance(Ref.EFUSE_OVERVOLTAGE_BOTTOM)
).rising.minimum

# Where the farthest LED falls below its 4.5 V in the trough of the ripple, in millivolts.
# These supplies have already used up every other tolerance of the brief. A frame limit that
# keeps 4.5 V here too, 0.172 A, would take two thirds of the light from every board.
TOO_LOW_IN_THE_TROUGH = {LOWEST_BEHIND_CABLE: 4442, LOWEST_27W: 4474}
# The weaker frame that the firmware shows once the Pi has reported the low supply.
STILL_TOO_LOW_WHEN_DIMMED = {LOWEST_BEHIND_CABLE: 4499}


def test_crest_and_trough_are_one_ripple_apart() -> None:
    apart = NOMINAL.ripple_crest.volts - NOMINAL.ripple_trough.volts
    assert isclose(apart, RIPPLE_VOLTS)


def too_low_in_the_trough(led_amps: float) -> dict[SupplyCase, int]:
    volts = {
        case: rail_voltages(case.ripple_trough, PI_LIMITED_AMPS, led_amps).farthest_led
        for case in LOW_CASES
    }
    return {
        case: round(1000 * low) for case, low in volts.items() if low < SUPPLY_MIN_VOLTS
    }


def test_only_the_lowest_supplies_leave_the_leds_too_little_in_the_trough() -> None:
    assert too_low_in_the_trough(LED_FRAME_AMPS_MAX) == TOO_LOW_IN_THE_TROUGH
    weak = too_low_in_the_trough(WEAK_SUPPLY_FRAME_AMPS_MAX)
    assert weak == STILL_TOO_LOW_WHEN_DIMMED


def switches_off(case: SupplyCase) -> bool:
    return case.volts > LOWEST_TRIP_VOLTS


def test_the_crest_of_the_ripple_does_not_switch_the_board_off() -> None:
    assert not switches_off(HIGH_AT_PLUG.ripple_crest)
    more_ripple = replace(HIGH_AT_PLUG, volts=HIGH_AT_PLUG.volts + 0.200 / 2)
    assert switches_off(more_ripple)


def test_dark_leds_stay_below_their_absolute_maximum() -> None:
    assert dark_led_volts(HIGHEST_AT_PLUG.ripple_crest) < SUPPLY_ABSOLUTE_MAX_VOLTS
    ten_percent_high = SupplyCase(1.10 * NOMINAL.volts)
    assert dark_led_volts(ten_percent_high) > SUPPLY_ABSOLUTE_MAX_VOLTS


def test_dark_leds_can_see_more_than_their_recommended_maximum() -> None:
    # The open risk in docs/power.md: nothing on the board lowers a high supply.
    assert dark_led_volts(HIGHEST_AT_PLUG) > SUPPLY_RECOMMENDED_MAX_VOLTS
