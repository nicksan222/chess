"""The LED switch must feed every allowed frame and hold a short below what the supply gives.

Calculated from the limits of the SK9822 and the TPS2553 (SLVS841G).
"""

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.led_supply import (
    ENABLE_LEAKAGE_AMPS,
    ENABLE_OFF_VOLTS_MAX,
    ENABLE_ON_VOLTS_MIN,
    led_frame_amps,
    led_limit_amps,
)
from pcb.board.power.spread import Spread
from pcb.board.power.supply import (
    PATH_AMPS,
    PI_3B_PEAK_AMPS,
    PI_4B_PEAK_AMPS,
    amps_with_shorted_leds,
)
from pcb.board.signals.clock_edges import PI_OUTPUT
from pcb.board.signals.levels.pins import Drive
from pcb.board.signals.levels.raspberry_pi import (
    BCM2711,
    BCM2711_ONLINE_HIGH,
    PROCESSORS,
    Processor,
)
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

LED_LIMIT = led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT))


def test_dark_leds_take_one_milliampere_each() -> None:
    assert round(led_frame_amps(0), 3) == 0.064


@pytest.mark.parametrize("brightness", [-1, 32])
def test_a_brightness_that_the_leds_do_not_have_is_rejected(brightness: int) -> None:
    with pytest.raises(ValueError, match="brightness must be 0 to 31"):
        led_frame_amps(brightness)


@pytest.mark.parametrize("ohms", [14e3, 240e3])
def test_a_resistor_outside_the_equations_is_rejected(ohms: float) -> None:
    with pytest.raises(ValueError, match="do not hold"):
        led_limit_amps(Spread.exactly(ohms))


def feeds_every_frame(led_limit: Spread) -> bool:
    return led_limit.minimum > LED_FRAME_AMPS_MAX


def test_the_brightest_allowed_frame_stays_below_the_limit() -> None:
    # Between all white at 2 and at 3 of 31. The firmware dims what is above it.
    assert led_frame_amps(2) < LED_FRAME_AMPS_MAX < led_frame_amps(3)
    assert feeds_every_frame(LED_LIMIT)
    assert not feeds_every_frame(led_limit_amps(Spread.within(68e3, 0.01)))


def leaves_enough_for_the_pi(led_limit: Spread, pi_amps: float) -> bool:
    """A short at the LEDs must not overload the supply: the Pi has to report it."""
    return amps_with_shorted_leds(pi_amps, led_limit) < PATH_AMPS


def test_shorted_leds_leave_the_pi_running() -> None:
    # `pi_5_power_test.py` has the Pi 5.
    assert leaves_enough_for_the_pi(LED_LIMIT, PI_3B_PEAK_AMPS)
    assert leaves_enough_for_the_pi(LED_LIMIT, PI_4B_PEAK_AMPS)
    too_small = led_limit_amps(Spread.within(16e3, 0.01))
    assert not leaves_enough_for_the_pi(too_small, PI_3B_PEAK_AMPS)


def enable_volts(source_volts: float, leakage_amps: float, pull_down: Spread) -> float:
    """The enable pin, behind the series resistor, with the leakage flowing into it."""
    series = resistance(Ref.LED_ENABLE_SERIES).maximum
    share = pull_down.minimum / (pull_down.minimum + series)
    return source_volts * share - leakage_amps * series


@pytest.mark.parametrize(
    "drives_high",
    [*(processor.drives_high for processor in PROCESSORS), BCM2711_ONLINE_HIGH],
    ids=["3B", "4B", "5", "4B online"],
)
def test_the_pi_switches_the_leds_on(drives_high: Drive) -> None:
    pull_down = resistance(Ref.LED_ENABLE_PULL_DOWN)
    source_volts = PI_OUTPUT.volts - drives_high.volts
    level = enable_volts(source_volts, ENABLE_LEAKAGE_AMPS, pull_down)
    assert level > ENABLE_ON_VOLTS_MIN


def stays_off(processor: Processor, pull_down_ohms: float) -> bool:
    """Before the Pi drives the line, leakage alone must not enable the switch."""
    leakage = processor.leakage_amps + ENABLE_LEAKAGE_AMPS
    return leakage * pull_down_ohms < ENABLE_OFF_VOLTS_MAX


@pytest.mark.parametrize("processor", PROCESSORS, ids=["3B", "4B", "5"])
def test_the_leds_stay_off_until_the_pi_drives_the_line(processor: Processor) -> None:
    # The board's own resistor is enough: no setting inside the Pi has to help.
    assert stays_off(processor, resistance(Ref.LED_ENABLE_PULL_DOWN).maximum)


def test_a_hot_4b_needs_the_smaller_pull_down() -> None:
    assert not stays_off(BCM2711, 1.01 * 100e3)
