"""The board must not switch itself off when its whole load vanishes at once.

The current that still flows in the cable lifts the input of the switch, and the over-voltage
comparator could take that for a supply that is too high. A normal supply leaves room for it.
One at the top of its tolerance does not, as docs/power.md says. Simulated in ngspice;
`power/running_board.py` lists what the model leaves out.
"""

import pytest

from pcb.board.power.input_switch import (
    LM393_BIAS_AMPS,
    LM393_OFFSET_VOLTS,
    SUBSTITUTE_REFERENCE_VOLTS,
)
from pcb.board.power.running_board import (
    APPROVED_CABLES_HENRY,
    CABLE_HENRY,
    SHORT_CABLE_HENRY,
    BulkCapacitor,
)
from pcb.board.power.supply import (
    HIGHEST_AT_PLUG,
    NOMINAL,
    PI_3B_PEAK_AMPS,
    PI_4B_PEAK_AMPS,
    PI_5_PEAK_AMPS,
    PI_LIMITED_AMPS,
    SupplyCase,
)
from pcb.board.power.supply_faults import (
    COLD_BULK,
    NEW_BULK,
    PI_5_RIDES_THROUGH_VOLTS,
    RIDES_THROUGH_VOLTS,
    WORN_AND_COLD_BULK,
    WORN_BULK,
    vanishing_load_program,
)
from pcb.board.power.switch_model import SwitchCorner
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.references import ComponentReference as Ref

QUICKEST = SwitchCorner.typical().quickest_trip()
CABLES = (SHORT_CABLE_HENRY, *APPROVED_CABLES_HENRY)
BULKS = {
    "new C1": NEW_BULK,
    "cold C1": COLD_BULK,
    "worn C1": WORN_BULK,
    "worn and cold C1": WORN_AND_COLD_BULK,
}
# The highest voltage at which each Pi may lose its load, and more than one at which it may not.
HIGHEST_VOLTS = {
    PI_3B_PEAK_AMPS: RIDES_THROUGH_VOLTS,
    PI_4B_PEAK_AMPS: RIDES_THROUGH_VOLTS,
    PI_5_PEAK_AMPS: PI_5_RIDES_THROUGH_VOLTS,
}
PIS = pytest.mark.parametrize("pi_amps", HIGHEST_VOLTS, ids=["3B", "4B", "5"])


def stays_on(
    volts: float,
    pi_amps: float,
    bulk: BulkCapacitor,
    cable_henry: float,
    switch: SwitchCorner = QUICKEST,
) -> None:
    program = vanishing_load_program(
        switch, bulk, SupplyCase(volts), pi_amps, cable_henry
    )
    # With an open switch there would be no load that could vanish.
    program.expect("before", 0.97 * volts, volts)
    run_program(program.expect("overvoltage_pin", 1.0, switch.overvoltage_pin_volts))


@PIS
@pytest.mark.parametrize("cable_henry", CABLES)
@pytest.mark.parametrize("bulk", BULKS)
def test_a_load_that_vanishes_does_not_open_the_input_switch(
    bulk: str, cable_henry: float, pi_amps: float
) -> None:
    stays_on(HIGHEST_VOLTS[pi_amps], pi_amps, BULKS[bulk], cable_henry)


@PIS
def test_that_holds_with_every_substitute_of_the_reference_and_the_comparators(
    pi_amps: float,
) -> None:
    # The plain LM393 is the first of them to trip. The capacitor and the cable are the worst of
    # the test above.
    switch = SwitchCorner.typical().quickest_trip(
        SUBSTITUTE_REFERENCE_VOLTS, LM393_OFFSET_VOLTS, LM393_BIAS_AMPS
    )
    volts = HIGHEST_VOLTS[pi_amps]
    stays_on(volts, pi_amps, WORN_AND_COLD_BULK, CABLE_HENRY, switch)


def test_a_supply_of_the_normal_voltage_has_room_for_its_ripple() -> None:
    assert NOMINAL.ripple_crest.volts < min(HIGHEST_VOLTS.values())


@PIS
def test_a_supply_that_is_a_little_higher_may_not_hold_the_board(
    pi_amps: float,
) -> None:
    with pytest.raises(ValueError, match="result_overvoltage_pin above"):
        stays_on(HIGHEST_VOLTS[pi_amps] + 0.1, pi_amps, WORN_AND_COLD_BULK, CABLE_HENRY)


def test_at_the_top_of_its_tolerance_even_a_held_pi_and_a_new_capacitor_trip_it() -> (
    None
):
    crest = HIGHEST_AT_PLUG.ripple_crest.volts
    with pytest.raises(ValueError, match="result_overvoltage_pin above"):
        stays_on(crest, PI_LIMITED_AMPS, NEW_BULK, CABLE_HENRY)


def test_a_divider_of_one_percent_would_open_it() -> None:
    early = QUICKEST.with_values(
        {Ref.OVERVOLTAGE_TOP: 0.99 * 18e3, Ref.OVERVOLTAGE_BOTTOM: 1.01 * 5.1e3}
    )
    with pytest.raises(ValueError, match="result_overvoltage_pin above"):
        stays_on(
            RIDES_THROUGH_VOLTS,
            PI_3B_PEAK_AMPS,
            WORN_AND_COLD_BULK,
            CABLE_HENRY,
            switch=early,
        )


def test_a_switch_that_is_open_before_is_no_proof() -> None:
    # It takes the supply for one that is too low, and opens at once.
    open_switch = QUICKEST.without(Ref.LOW_SUPPLY_TOP)
    with pytest.raises(ValueError, match="result_before below"):
        stays_on(
            NOMINAL.volts, PI_3B_PEAK_AMPS, NEW_BULK, CABLE_HENRY, switch=open_switch
        )
