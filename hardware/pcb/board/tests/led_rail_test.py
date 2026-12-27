"""The LED switch must feed every allowed frame and hold a short below the eFuse.

Calculated from the limits of the SK9822-A and the TPS2553 (SLVS841G). The expected
figures are those of section 3 of the hardware data sheet, to the digits that it states.
"""

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.efuse import current_limit_amps
from pcb.board.power.led_supply import (
    ENABLE_LEAKAGE_AMPS,
    ENABLE_OFF_VOLTS_MAX,
    ENABLE_ON_VOLTS_MIN,
    led_frame_amps,
    led_limit_amps,
)
from pcb.board.power.spread import Spread
from pcb.board.power.supply import (
    PI_3B_PEAK_AMPS,
    PI_4B_PEAK_AMPS,
    amps_with_shorted_leds,
)
from shared.electronics.base import ComponentReference as Ref
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

LED_LIMIT = led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT))
EFUSE_LIMIT = current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT))

# Raspberry Pi documentation, GPIO voltage specifications (BCM2837): the output is at
# least this high at 2 mA, and an input leaks at most this much.
PI_OUTPUT_HIGH_VOLTS_MIN = 3.0
PI_LEAKAGE_AMPS_MAX = 5e-6


@pytest.mark.parametrize(
    ("brightness", "amps", "places"),
    [(0, 0.064, 3), (1, 0.175, 3), (2, 0.287, 3), (3, 0.398, 3), (31, 3.52, 2)],
)
def test_the_frame_currents_are_those_of_the_data_sheet(
    brightness: int, amps: float, places: int
) -> None:
    assert round(led_frame_amps(brightness), places) == amps


@pytest.mark.parametrize("brightness", [-1, 32])
def test_a_brightness_that_the_leds_do_not_have_is_rejected(brightness: int) -> None:
    with pytest.raises(ValueError, match="brightness must be 0 to 31"):
        led_frame_amps(brightness)


def test_the_switch_limit_is_that_of_the_data_sheet() -> None:
    assert [
        round(amps, 3)
        for amps in (LED_LIMIT.minimum, LED_LIMIT.typical, LED_LIMIT.maximum)
    ] == [0.547, 0.607, 0.676]


@pytest.mark.parametrize("ohms", [14e3, 240e3])
def test_a_resistor_outside_the_equations_is_rejected(ohms: float) -> None:
    with pytest.raises(ValueError, match="do not hold"):
        led_limit_amps(Spread.exactly(ohms))


def feeds_every_frame(led_limit: Spread) -> bool:
    return led_limit.minimum > LED_FRAME_AMPS_MAX


def test_the_brightest_allowed_frame_stays_below_the_limit() -> None:
    assert round(led_frame_amps(3), 3) == LED_FRAME_AMPS_MAX
    assert feeds_every_frame(LED_LIMIT)
    assert not feeds_every_frame(led_limit_amps(Spread.within(68e3, 0.01)))


def stays_below_the_efuse(led_limit: Spread, pi_amps: float) -> bool:
    """A short at the LEDs must not switch off the Pi, which has to report it."""
    return amps_with_shorted_leds(pi_amps, led_limit) < EFUSE_LIMIT.minimum


def test_shorted_leds_leave_the_pi_running() -> None:
    assert round(amps_with_shorted_leds(PI_3B_PEAK_AMPS, LED_LIMIT), 2) == 2.17
    assert stays_below_the_efuse(LED_LIMIT, PI_3B_PEAK_AMPS)
    assert stays_below_the_efuse(LED_LIMIT, PI_4B_PEAK_AMPS)
    too_small = led_limit_amps(Spread.within(30e3, 0.01))
    assert not stays_below_the_efuse(too_small, PI_3B_PEAK_AMPS)


def enable_volts(source_volts: float, leakage_amps: float, pull_down: Spread) -> float:
    """The enable pin, behind the series resistor, with the leakage flowing into it."""
    series = resistance(Ref.LED_ENABLE_SERIES).maximum
    share = pull_down.minimum / (pull_down.minimum + series)
    return source_volts * share - leakage_amps * series


def test_the_pi_switches_the_leds_on() -> None:
    pull_down = resistance(Ref.LED_ENABLE_PULL_DOWN)
    level = enable_volts(PI_OUTPUT_HIGH_VOLTS_MIN, ENABLE_LEAKAGE_AMPS, pull_down)
    assert level > ENABLE_ON_VOLTS_MIN


def stays_off(pull_down: Spread) -> bool:
    """Before the Pi's pin becomes an output, leakage alone must not enable the switch."""
    leakage = PI_LEAKAGE_AMPS_MAX + ENABLE_LEAKAGE_AMPS
    return leakage * pull_down.maximum < ENABLE_OFF_VOLTS_MAX


def test_the_leds_stay_off_until_the_pi_drives_the_line() -> None:
    assert stays_off(resistance(Ref.LED_ENABLE_PULL_DOWN))
    assert not stays_off(Spread.within(150e3, 0.01))
