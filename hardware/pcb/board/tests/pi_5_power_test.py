"""A Raspberry Pi 5 takes more current than the other models, and only the supply limits it.

Its currents are its maker's published figures. `docs/power.md` shows the voltages.
"""

from pcb.board.power.supply import (
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PATH_AMPS,
    PI_3B_PEAK_AMPS,
    PI_5_COOLED_AMPS,
    PI_5_IDLE_AMPS,
    PI_5_PEAK_AMPS,
    PI_5_THROTTLED_AMPS,
    SupplyCase,
    amps_with_pi,
    amps_with_shorted_leds,
    rail_voltages,
)
from pcb.board.power.supply_faults import RATED_27W
from pcb.board.tests.power_figures import LED_LIMIT
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX, SUPPLY_MIN_VOLTS


def test_the_15_w_supply_gives_the_highest_peak_of_a_pi_5() -> None:
    """The board itself limits nothing below the rating of the supply."""

    def enough(led_amps: float) -> bool:
        return amps_with_pi(PI_5_PEAK_AMPS, led_amps) < PATH_AMPS

    assert enough(LED_FRAME_AMPS_MAX)
    assert not enough(2 * LED_FRAME_AMPS_MAX)


def test_shorted_leds_and_a_pi_5_at_its_peak_ask_the_15_w_supply_for_too_much() -> None:
    """The text in docs/power.md says so. The supply decides what happens then."""
    peak = amps_with_shorted_leds(PI_5_PEAK_AMPS, LED_LIMIT)
    assert PATH_AMPS < peak < RATED_27W.amps
    assert amps_with_shorted_leds(PI_5_COOLED_AMPS, LED_LIMIT) < PATH_AMPS


def test_only_a_pi_5_that_slows_itself_down_takes_less_than_a_3b_at_its_peak() -> None:
    """What the other tests show for the 3B at its peak does not hold for a cooled one."""
    assert PI_5_THROTTLED_AMPS < PI_3B_PEAK_AMPS < PI_5_COOLED_AMPS < PI_5_PEAK_AMPS


def leds_work(case: SupplyCase, pi_amps: float) -> bool:
    rails = rail_voltages(case, pi_amps, LED_FRAME_AMPS_MAX)
    return rails.farthest_led > SUPPLY_MIN_VOLTS


def test_only_a_weak_supply_needs_a_pi_5_that_is_held_back() -> None:
    assert leds_work(NOMINAL, PI_5_PEAK_AMPS)
    assert leds_work(LOWEST_BEHIND_CABLE, PI_5_IDLE_AMPS)
    assert not leds_work(LOWEST_BEHIND_CABLE, PI_5_THROTTLED_AMPS)
