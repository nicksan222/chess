"""The LED supply must be up, and its fault line quiet, when the firmware counts on it.

Simulated in ngspice from the limits of SLVS841G; `power/led_startup.py` lists what the
model leaves out.
"""

from dataclasses import replace

import pytest

from pcb.board.power.led_startup import LedRail, hardest_start, slowest_start
from pcb.board.power.led_supply import (
    FAULT_DELAY_SECONDS,
    TURN_ON_SECONDS_MAX,
    led_frame_amps,
    led_limit_amps,
)
from pcb.board.power.spread import Spread
from pcb.board.power.supply import (
    LOW_AT_PLUG,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PI_LIMITED_AMPS,
    PI_WARNING_VOLTS,
    SupplyCase,
)
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.sk9822 import (
    LED_ENABLE_BLANKING_S,
    LED_FAULT_MASK_S,
    SUPPLY_MIN_VOLTS,
)

APPROVED = LedRail.approved()
# FAULT may stay low for its delay after the overload has ended.
LAST_LIMIT_SECONDS = LED_FAULT_MASK_S - FAULT_DELAY_SECONDS.maximum


def in_time(rail: LedRail, case: SupplyCase) -> dict[str, float]:
    program = slowest_start(rail, case, PI_LIMITED_AMPS)
    program.expect("usable", 0, LED_ENABLE_BLANKING_S)
    return run_program(program.expect("limit_end", 0, LAST_LIMIT_SECONDS))


@pytest.mark.parametrize("case", [NOMINAL, LOWEST_BEHIND_CABLE])
def test_the_leds_have_their_supply_before_the_first_real_frame(
    case: SupplyCase,
) -> None:
    in_time(APPROVED, case)


def test_the_charging_time_follows_from_charge_and_current() -> None:
    # Charge over current, less what the dark LEDs take: an independent estimate.
    farads = APPROVED.bulk_farads.maximum + APPROVED.ceramic_farads.maximum
    charging_amps = APPROVED.limit_amps.minimum - led_frame_amps(0)
    estimate = SUPPLY_MIN_VOLTS * farads / charging_amps
    measured = in_time(APPROVED, NOMINAL)["result_usable"] - TURN_ON_SECONDS_MAX
    assert abs(measured - estimate) < 0.1 * estimate


@pytest.mark.parametrize(
    "rail",
    [
        replace(APPROVED, bulk_farads=Spread.within(1000e-6, 0.2)),
        replace(APPROVED, limit_amps=led_limit_amps(Spread.within(100e3, 0.01))),
    ],
    ids=["larger capacitor", "lower limit"],
)
def test_a_slower_supply_is_noticed(rail: LedRail) -> None:
    with pytest.raises(ValueError, match="ASSERTION FAILED"):
        in_time(rail, NOMINAL)


def stays_unnoticed(rail: LedRail, case: SupplyCase) -> None:
    """The Pi must not report a low supply because the LEDs are switched on."""
    program = hardest_start(rail, case, PI_LIMITED_AMPS)
    run_program(program.expect("pi_lowest", PI_WARNING_VOLTS, case.volts))


@pytest.mark.parametrize("case", [NOMINAL, LOW_AT_PLUG])
def test_switching_the_leds_on_does_not_look_like_a_weak_supply(
    case: SupplyCase,
) -> None:
    stays_unnoticed(APPROVED, case)


def test_an_unlimited_switch_would_look_like_a_weak_supply() -> None:
    unlimited = replace(APPROVED, limit_amps=Spread.exactly(5))
    with pytest.raises(ValueError, match="result_pi_lowest below"):
        stays_unnoticed(unlimited, LOW_AT_PLUG)
