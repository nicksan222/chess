"""The LEDs must work with the largest current that their maker allows for each colour.

The figures are those of the sheet of the ordered part, Opsco SK9822-A-000 Rev B/0, page 6:
16 to 21 mA per colour at 25 C and 1 V across the driver, 1 mA standing current (typical), and
colours that are dimmed by pulses of full height. The sheet has no figure for a warm LED.
"""

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.led_supply import led_frame_amps, led_limit_amps
from pcb.board.power.supply import (
    LOW_CASES,
    LOWEST_BEHIND_CABLE,
    PI_LIMITED_AMPS,
    SupplyCase,
    rail_voltages,
)
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import (
    CHANNEL_AMPS_MAX,
    LED_FRAME_AMPS_MAX,
    PLAYER_BRIGHTNESS_MAX,
    SUPPLY_MIN_VOLTS,
    WEAK_SUPPLY_FRAME_AMPS_MAX,
)

LEDS = 64
SHEET_COLOUR_AMPS = 0.021
SHEET_STANDING_AMPS = LEDS * 0.001
SWITCH_LIMIT_AMPS = led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT)).minimum


def drawn_amps(frame_limit: float, counted_colour_amps: float) -> float:
    """What a frame at the firmware's limit draws, if it counts so much for a colour."""
    counted = frame_limit - SHEET_STANDING_AMPS
    return SHEET_STANDING_AMPS + counted * SHEET_COLOUR_AMPS / counted_colour_amps


def test_a_frame_draws_no_more_than_the_firmware_counts() -> None:
    for limit in (LED_FRAME_AMPS_MAX, WEAK_SUPPLY_FRAME_AMPS_MAX):
        assert drawn_amps(limit, CHANNEL_AMPS_MAX) <= limit
    # Counting only the 18 mA of the part name would let the brightest frame draw 0.421 A.
    assert round(drawn_amps(LED_FRAME_AMPS_MAX, 0.018), 3) == 0.421


def farthest_led_volts(case: SupplyCase, counted_colour_amps: float) -> float:
    led_amps = drawn_amps(LED_FRAME_AMPS_MAX, counted_colour_amps)
    return rail_voltages(case, PI_LIMITED_AMPS, led_amps).farthest_led


@pytest.mark.parametrize("case", LOW_CASES)
def test_the_brightest_frame_leaves_the_farthest_led_its_voltage(
    case: SupplyCase,
) -> None:
    assert farthest_led_volts(case, CHANNEL_AMPS_MAX) >= SUPPLY_MIN_VOLTS


def test_counting_too_little_for_a_colour_is_noticed() -> None:
    assert farthest_led_volts(LOWEST_BEHIND_CABLE, 0.018) < SUPPLY_MIN_VOLTS


def feeds_every_pulse(brightness: int) -> bool:
    """All colours of all LEDs may be on in the same moment, however dark the picture is."""
    return led_frame_amps(brightness) < SWITCH_LIMIT_AMPS


def test_pulses_that_fall_together_stay_below_the_switch_limit() -> None:
    assert feeds_every_pulse(PLAYER_BRIGHTNESS_MAX)
    assert not feeds_every_pulse(PLAYER_BRIGHTNESS_MAX + 1)
