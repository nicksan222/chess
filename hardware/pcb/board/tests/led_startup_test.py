"""The LED supply must be up, and its fault line quiet, when the firmware counts on it.

Simulated in ngspice from the limits of SLVS841G, and for the other switch that fits the
same pads from those of DS41186; `power/led_startup.py` lists what the model leaves out.
"""

import math
from dataclasses import replace

import pytest

from pcb.board.power.contract import resistance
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
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import (
    LED_ENABLE_BLANKING_S,
    LED_FAULT_MASK_S,
    SUPPLY_MIN_VOLTS,
)

APPROVED = LedRail.approved()


def ap22653(limit_ohms: Spread) -> LedRail:
    """The LED supply behind a Diodes AP22653W6-7: DS41186 Rev. 5-2, March 2026.

    Page 5: 4 ms to turn on, the limit at 4.5 V, and about 7 A over the resistor in kohm into a
    short: 700 mA at 10 kohm, 350 mA at 20 kohm, 140 mA at 49.9 kohm. That is a typical value,
    so a quarter less is assumed. Page 10 has the equation of the lowest limit.
    """
    kilohm = limit_ohms.maximum / 1000
    lowest = 28.955 / math.pow(kilohm, 1.075)
    return replace(
        APPROVED,
        limit_amps=Spread.exactly(lowest),
        turn_on_seconds=4e-3,
        shorted_amps=0.75 * 7.0 / kilohm,
    )


OTHER_SWITCH = ap22653(resistance(Ref.LED_SWITCH_LIMIT))
# FAULT may stay low for its delay after the overload has ended: at most 11 ms, and 20 ms with
# the other switch (DS41186, page 6).
FAULT_DELAYS = {APPROVED: FAULT_DELAY_SECONDS.maximum, OTHER_SWITCH: 20e-3}
EITHER_SWITCH = pytest.mark.parametrize(
    "rail", [APPROVED, OTHER_SWITCH], ids=["TPS2553", "AP22653"]
)


def in_time(rail: LedRail, case: SupplyCase, fault_delay: float) -> dict[str, float]:
    program = slowest_start(rail, case, PI_LIMITED_AMPS)
    program.expect("usable", 0, LED_ENABLE_BLANKING_S)
    return run_program(program.expect("limit_end", 0, LED_FAULT_MASK_S - fault_delay))


@EITHER_SWITCH
@pytest.mark.parametrize("case", [NOMINAL, LOWEST_BEHIND_CABLE])
def test_the_leds_have_their_supply_before_the_first_real_frame(
    case: SupplyCase, rail: LedRail
) -> None:
    in_time(rail, case, FAULT_DELAYS[rail])


def test_the_charging_time_follows_from_charge_and_current() -> None:
    # Charge over current, less what the dark LEDs take: an independent estimate.
    farads = APPROVED.bulk_farads.maximum + APPROVED.ceramic_farads.maximum
    charging_amps = APPROVED.limit_amps.minimum - led_frame_amps(0)
    estimate = SUPPLY_MIN_VOLTS * farads / charging_amps
    delay = FAULT_DELAYS[APPROVED]
    measured = in_time(APPROVED, NOMINAL, delay)["result_usable"] - TURN_ON_SECONDS_MAX
    assert abs(measured - estimate) < 0.1 * estimate


@pytest.mark.parametrize(
    "rail",
    [
        replace(APPROVED, bulk_farads=Spread.within(2200e-6, 0.2)),
        replace(APPROVED, limit_amps=led_limit_amps(Spread.within(150e3, 0.01))),
        replace(OTHER_SWITCH, bulk_farads=Spread.within(1000e-6, 0.2)),
        ap22653(Spread.within(68e3, 0.01)),
    ],
    ids=[
        "larger capacitor",
        "lower limit",
        "larger capacitor behind AP22653",
        "lower limit of AP22653",
    ],
)
def test_a_slower_supply_is_noticed(rail: LedRail) -> None:
    with pytest.raises(ValueError, match="ASSERTION FAILED: result_usable above"):
        in_time(rail, NOMINAL, 0.0)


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
