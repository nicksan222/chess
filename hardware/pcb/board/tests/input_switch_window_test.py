"""The input switch must pass every normal supply, and open for one that is higher.

Calculated from the limits in the data sheets of its reference, its comparator and its divider.
"""

from pathlib import Path

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.input_switch import (
    COMPARATOR_HEADROOM_VOLTS,
    LM393_BIAS_AMPS,
    LM393_OFFSET_VOLTS,
    LM393A_BIAS_AMPS,
    ON_RESISTANCE_OHMS_MAX,
    REFERENCE_AMPS_MIN,
    REFERENCE_VOLTS,
    SUBSTITUTE_REFERENCE_VOLTS,
    approved_overvoltage_window,
    comparator_supply_volts,
    overvoltage_window,
    reference_amps,
)
from pcb.board.power.rocker import RockerNetwork, rocker_thresholds
from pcb.board.power.single_faults import TOO_HIGH_VOLTS
from pcb.board.power.spread import Spread
from pcb.board.power.supply import HIGHEST_AT_PLUG, SupplyCase
from pcb.board.power.supply_faults import PI_VOLTS_ABSOLUTE_MAX
from shared.components import DUAL_COMPARATOR, SHUNT_REFERENCE
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import (
    SUPPLY_ABSOLUTE_MAX_VOLTS,
    SUPPLY_RECOMMENDED_MAX_VOLTS,
)

TOP, BOTTOM = resistance(Ref.OVERVOLTAGE_TOP), resistance(Ref.OVERVOLTAGE_BOTTOM)


def passes_every_normal_supply(window: Spread) -> bool:
    """The highest voltage that the brief of the supply allows, with its ripple on top."""
    return window.minimum > HIGHEST_AT_PLUG.ripple_crest.volts


def test_the_highest_normal_supply_passes_and_the_pi_never_sees_its_limit() -> None:
    window = approved_overvoltage_window()
    assert passes_every_normal_supply(window)
    assert window.maximum < PI_VOLTS_ABSOLUTE_MAX


def test_the_window_is_that_of_a_calculation_by_hand() -> None:
    # 1.224 V * (1 + 17.966 / 5.110) - 0.9 mV, 1.240 V * (1 + 18 / 5.1) and
    # 1.256 V * (1 + 18.034 / 5.090), with 0.1 % and 25 ppm over 35 K for the resistors.
    window = approved_overvoltage_window()
    assert [round(volts, 2) for volts in (window.minimum, window.maximum)] == [
        5.53,
        5.71,
    ]
    assert round(window.typical, 2) == 5.62


def test_resistors_of_one_percent_would_make_the_window_too_wide() -> None:
    window = overvoltage_window(Spread.within(18e3, 0.01), Spread.within(5.1e3, 0.01))
    assert not passes_every_normal_supply(window)


# The limits in which each substitute differs from the approved part.
PLAIN_LM393 = {"offset": LM393_OFFSET_VOLTS, "bias": LM393_BIAS_AMPS}
COMPARATORS = {
    "ST LM393ADT": {"bias": LM393A_BIAS_AMPS},
    "onsemi LM393DR2G": PLAIN_LM393,
    "ST LM393DT": PLAIN_LM393,
}
REFERENCES = {
    "Diodes TLV431BFTA": {"reference": SUBSTITUTE_REFERENCE_VOLTS},
    "TI TLV431BCDBZR": {"reference": SUBSTITUTE_REFERENCE_VOLTS},
}
SUBSTITUTES = COMPARATORS | REFERENCES
# The most that docs/bring-up.md allows a measured supply. Its ripple comes on top.
MEASURED_SUPPLY = SupplyCase(SUPPLY_RECOMMENDED_MAX_VOLTS)
BRING_UP = (Path(__file__).resolve().parents[4] / "docs/bring-up.md").read_text()
TOGETHER = [
    comparator | reference
    for comparator in COMPARATORS.values()
    for reference in REFERENCES.values()
]


@pytest.mark.parametrize("limits", [{}, *SUBSTITUTES.values(), *TOGETHER])
def test_whatever_may_be_fitted_trips_where_bring_up_expects_it(
    limits: dict[str, Spread],
) -> None:
    # The Pi needs more room than that: `runaway_supply_test.py` has the worst of these.
    window = overvoltage_window(TOP, BOTTOM, **limits)
    assert MEASURED_SUPPLY.ripple_crest.volts < window.minimum
    assert window.maximum < TOO_HIGH_VOLTS


def test_a_reference_for_125_c_would_trip_too_late() -> None:
    # The TLV431BQ of TI (SLVS139Z 5.7). At 25 C it is as good as the others, and its file warns.
    late = overvoltage_window(TOP, BOTTOM, reference=Spread(1.221, 1.240, 1.265))
    assert late.maximum > TOO_HIGH_VOLTS


def test_a_substitute_that_does_not_pass_every_normal_supply_has_that_condition() -> (
    None
):
    # It stands in the files of both parts, before the colon, so the buyer reads it too.
    limit = f"at most {MEASURED_SUPPLY.volts} V"
    assert f"without load {limit}" in BRING_UP.partition("### supply-voltage")[2]
    condition = (
        f"only after the supply measured {limit} without load "
        "(docs/bring-up.md, supply-voltage)"
    )
    found = {
        text.partition(" (")[0]: condition in text.partition(":")[0]
        for product in (DUAL_COMPARATOR, SHUNT_REFERENCE)
        for text in product.sourcing.substitutes
        if not text.startswith("never ")
    }
    assert found == {
        name: not passes_every_normal_supply(overvoltage_window(TOP, BOTTOM, **limits))
        for name, limits in SUBSTITUTES.items()
    }


def test_the_first_substitutes_of_both_chips_pass_together() -> None:
    first = COMPARATORS["ST LM393ADT"] | REFERENCES["Diodes TLV431BFTA"]
    assert passes_every_normal_supply(overvoltage_window(TOP, BOTTOM, **first))


def test_the_window_does_not_protect_the_leds_from_a_high_supply() -> None:
    # The open risk in docs/power.md: this trip point is no guard for the LED rail.
    assert approved_overvoltage_window().maximum > SUPPLY_ABSOLUTE_MAX_VOLTS


def test_the_switch_takes_little_from_a_low_supply() -> None:
    # Warm and at its upper limit. The farthest LED has some 29 mV to spare at the lowest
    # supply, and each milliohm costs it 1.3 mV.
    assert ON_RESISTANCE_OHMS_MAX <= 0.030


def test_the_reference_gets_its_current_at_the_lowest_supply_of_a_running_board() -> (
    None
):
    # Every threshold of the input switch hangs on it. `short_circuit_test.py` has the short.
    lowest = min(
        rocker_thresholds(RockerNetwork.approved(), **limits).falling.minimum
        for limits in ({}, *SUBSTITUTES.values(), *TOGETHER)
    )
    assert reference_amps(comparator_supply_volts(lowest)) > REFERENCE_AMPS_MIN


def test_a_supply_that_is_too_high_leaves_the_comparators_room_at_their_inputs() -> (
    None
):
    # Both inputs lie at the voltage of the reference when the comparator turns. A supply that
    # is too low leaves less room than any sheet asks for, see docs/pcb-assumptions.md.
    supply = comparator_supply_volts(HIGHEST_AT_PLUG.volts)
    assert supply - REFERENCE_VOLTS.maximum > COMPARATOR_HEADROOM_VOLTS
