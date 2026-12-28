"""A short circuit while the board runs must not reach the Pi, the supply or the eFuse.

Simulated in ngspice with the reaction times of both switches, first at the LEDs, then on +5V.
`power/running_board.py` lists what the model leaves out.
"""

from dataclasses import replace
from math import sqrt

import pytest

from pcb.board.power.ceramic_bias import INPUT_4U7
from pcb.board.power.contract import resistance
from pcb.board.power.efuse import INPUT_VOLTS_MAX, current_limit_amps
from pcb.board.power.running_board import BulkCapacitor
from pcb.board.power.spread import Spread
from pcb.board.power.supply import (
    HIGH_AT_PLUG,
    HIGHEST_AT_PLUG,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PI_3B_PEAK_AMPS,
    PI_LIMITED_AMPS,
    SupplyCase,
)
from pcb.board.power.supply_faults import (
    COLD_BULK,
    NEW_BULK,
    PI_FLOOR_VOLTS,
    PI_RIDE_THROUGH_SECONDS,
    SHORTED_WIRE_OHMS,
    SHORTS_OHMS,
    WORN_BULK,
    five_volt_short_program,
    led_short_program,
)
from pcb.board.power.usb_input import InputCorner, UsbInput
from pcb.board.power.usb_inrush import (
    APPROVED_CABLES_HENRY,
    CABLE_HENRY,
    CABLES_HENRY,
    LONG_CABLE_HENRY,
)
from pcb.harness.base.spice.render.program import run_program
from shared.components.power_supply import POWER_SUPPLY_RATED_AMPERES
from shared.electronics.references import ComponentReference as Ref

INPUT = UsbInput.approved()
QUICKEST_TRIP, LATEST_TRIP = INPUT.quickest_trip(), INPUT.latest_trip()
EFUSE_LIMIT_AMPS = current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT)).maximum


def keeps_the_pi_running(
    bulk: BulkCapacitor,
    case: SupplyCase,
    pi_amps: float,
    *,
    usb: UsbInput = INPUT,
    cable_henry: float = CABLE_HENRY,
) -> None:
    program = led_short_program(usb, bulk, case, pi_amps, cable_henry)
    program.expect("below", 0, PI_RIDE_THROUGH_SECONDS)
    run_program(program.expect("after", PI_FLOOR_VOLTS, case.volts))


@pytest.mark.parametrize("cable_henry", APPROVED_CABLES_HENRY)
@pytest.mark.parametrize(
    "bulk", [NEW_BULK, COLD_BULK, WORN_BULK], ids=["new C1", "cold C1", "worn C1"]
)
@pytest.mark.parametrize(
    ("case", "pi_amps"),
    [
        (NOMINAL, PI_3B_PEAK_AMPS),
        (NOMINAL.ripple_crest, PI_3B_PEAK_AMPS),
        (LOWEST_BEHIND_CABLE, PI_LIMITED_AMPS),
    ],
    ids=["3B at its peak", "the same with ripple", "lowest supply"],
)
def test_a_short_at_the_leds_takes_the_voltage_from_the_pi_only_for_a_moment(
    bulk: BulkCapacitor, case: SupplyCase, pi_amps: float, cable_henry: float
) -> None:
    keeps_the_pi_running(bulk, case, pi_amps, cable_henry=cable_henry)


def test_without_a_large_c1_the_pi_would_lose_its_voltage() -> None:
    small = BulkCapacitor(0.8 * 47e-6, NEW_BULK.ohms)
    with pytest.raises(ValueError, match="result_below above"):
        keeps_the_pi_running(small, NOMINAL, PI_3B_PEAK_AMPS)


def test_a_faster_filter_would_take_the_short_for_an_overvoltage() -> None:
    faster = replace(INPUT, overvoltage_filter=Spread.within(220e-12, 0.1))
    with pytest.raises(ValueError, match="result_below above"):
        keeps_the_pi_running(NEW_BULK, NOMINAL, PI_3B_PEAK_AMPS, usb=faster)


@pytest.mark.parametrize(
    ("bulk", "case", "cable_henry"),
    [
        (NEW_BULK, HIGH_AT_PLUG, CABLE_HENRY),
        (WORN_BULK, NOMINAL, LONG_CABLE_HENRY),
    ],
    ids=["high supply", "long cable"],
)
def test_a_short_at_the_leds_can_switch_the_whole_board_off(
    bulk: BulkCapacitor, case: SupplyCase, cable_henry: float
) -> None:
    # Said in docs/power.md. The supply is then above the voltage at which the eFuse restarts.
    with pytest.raises(ValueError, match="result_below above"):
        keeps_the_pi_running(bulk, case, PI_3B_PEAK_AMPS, cable_henry=cable_henry)


def survives_the_short(
    usb: InputCorner,
    limit_amps: float,
    case: SupplyCase,
    cable_henry: float = CABLE_HENRY,
    short_ohms: float = SHORTED_WIRE_OHMS,
) -> dict[str, float]:
    program = five_volt_short_program(usb, limit_amps, case, cable_henry, short_ohms)
    program.expect("vbus", case.volts, INPUT_VOLTS_MAX).expect("peak_amps", 0, 100)
    return run_program(program.expect("held_amps", 0, POWER_SUPPLY_RATED_AMPERES))


@pytest.mark.parametrize("short_ohms", SHORTS_OHMS)
@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
@pytest.mark.parametrize(
    "case", [NOMINAL, HIGHEST_AT_PLUG], ids=["nominal", "highest, no cable loss"]
)
def test_a_short_on_five_volts_harms_neither_the_supply_nor_the_efuse(
    case: SupplyCase, cable_henry: float, short_ohms: float
) -> None:
    survives_the_short(LATEST_TRIP, EFUSE_LIMIT_AMPS, case, cable_henry, short_ohms)


@pytest.mark.parametrize("short_ohms", SHORTS_OHMS)
@pytest.mark.parametrize("cable_henry", APPROVED_CABLES_HENRY)
def test_after_a_short_on_five_volts_the_efuse_tries_again(
    cable_henry: float, short_ohms: float
) -> None:
    case = NOMINAL.ripple_crest
    results = survives_the_short(
        QUICKEST_TRIP, EFUSE_LIMIT_AMPS, case, cable_henry, short_ohms
    )
    assert results["result_held_amps"] > 0.9 * EFUSE_LIMIT_AMPS


@pytest.mark.parametrize(
    ("case", "cable_henry"),
    [(HIGH_AT_PLUG, CABLE_HENRY), (NOMINAL, LONG_CABLE_HENRY)],
    ids=["high supply", "long cable"],
)
def test_a_short_on_five_volts_can_leave_the_board_off(
    case: SupplyCase, cable_henry: float
) -> None:
    # Said in docs/power.md.
    results = survives_the_short(
        QUICKEST_TRIP, EFUSE_LIMIT_AMPS, case, cable_henry, short_ohms=0.1
    )
    assert results["result_held_amps"] < 0.001


def test_the_spike_of_the_cut_is_that_of_the_data_sheet_equation() -> None:
    """SLVSFC9C equation 24: the current in the cable charges the input capacitor."""
    results = survives_the_short(LATEST_TRIP, EFUSE_LIMIT_AMPS, NOMINAL)
    farads = INPUT.large_farads.minimum * INPUT_4U7.share_left(NOMINAL.volts)
    peak = NOMINAL.volts + results["result_peak_amps"] * sqrt(CABLE_HENRY / farads)
    assert abs(results["result_vbus"] - peak) < 0.1 * peak


def test_a_limit_above_the_rating_of_the_supply_is_noticed() -> None:
    # What 1 kohm on ILM would give at most.
    with pytest.raises(ValueError, match="result_held_amps above"):
        survives_the_short(
            LATEST_TRIP, current_limit_amps(Spread.exactly(1000.0)).maximum, NOMINAL
        )


def test_without_input_capacitors_the_spike_would_exceed_the_rating() -> None:
    none = Spread.exactly(1e-9)
    bare = replace(INPUT, large_farads=none, bypass_farads=none)
    with pytest.raises(ValueError, match="result_vbus above"):
        survives_the_short(bare.latest_trip(), EFUSE_LIMIT_AMPS, NOMINAL)
