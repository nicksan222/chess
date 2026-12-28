"""Limits must survive a calculation, and part values must come from the contract."""

import math
import re

import pytest

from pcb.board.power.contract import capacitance, resistance
from pcb.board.power.spread import Spread, total, worst_case
from shared.dimensions import STRIP_PLACEMENTS
from shared.electronics.references import ComponentReference as Ref


def test_a_tolerance_spreads_to_both_sides() -> None:
    assert Spread.within(100, 0.01) == Spread(99, 100, 101)
    assert Spread.exactly(5) == Spread(5, 5, 5)


@pytest.mark.parametrize(
    "limits", [(2, 1, 3), (1, 3, 2), (float("nan"), 1, 2), (0, 1, float("inf"))]
)
def test_limits_out_of_order_are_rejected(limits: tuple[float, float, float]) -> None:
    with pytest.raises(ValueError, match="rising order"):
        Spread(*limits)


@pytest.mark.parametrize("tolerance", [-0.01, 1])
def test_an_impossible_tolerance_is_rejected(tolerance: float) -> None:
    with pytest.raises(ValueError, match="fraction"):
        Spread.within(1, tolerance)


def test_the_worst_case_takes_the_opposite_ends_of_a_ratio() -> None:
    def ratio(over: float, under: float) -> float:
        return over / under

    assert worst_case(ratio, Spread(9, 10, 11), Spread(4, 5, 8)) == Spread(
        9 / 8, 2, 11 / 4
    )


def test_the_limits_of_a_sum_add_up() -> None:
    assert total(Spread(1, 2, 3), Spread(10, 20, 30)) == Spread(11, 22, 33)


@pytest.mark.parametrize(
    ("reference", "ohms", "tolerance"),
    [
        (Ref.EFUSE_CURRENT_LIMIT, 1300, 0.01),
        (Ref.EFUSE_OVERVOLTAGE_TOP, 47_000, 0.00125),
        (Ref.EFUSE_OVERVOLTAGE_BOTTOM, 13_000, 0.00125),
        (Ref.ROCKER_SERIES, 220, 0.01),
        (Ref.LED_CLOCK_TERMINATION, 56, 0.01),
    ],
)
def test_resistors_follow_the_contract(
    reference: Ref, ohms: float, tolerance: float
) -> None:
    value = resistance(reference)
    assert math.isclose(value.typical, ohms)
    assert math.isclose(value.maximum, ohms * (1 + tolerance))


@pytest.mark.parametrize(
    ("reference", "farads", "tolerance"),
    [
        (Ref.EFUSE_SLEW_RATE, 10e-9, 0.1),
        (Ref.INPUT_CAPACITOR, 4.7e-6, 0.1),
        (Ref.LED_BULK, 470e-6, 0.2),
    ],
)
def test_capacitors_follow_the_contract(
    reference: Ref, farads: float, tolerance: float
) -> None:
    value = capacitance(reference)
    assert math.isclose(value.typical, farads)
    assert math.isclose(value.maximum, farads * (1 + tolerance))


def test_every_approved_capacitor_has_the_assumed_tolerance_letter() -> None:
    parts = {placed.part for placed in STRIP_PLACEMENTS.values() if placed.part}
    letters = {
        part.key: re.search(r"\d([KM])", part.mpn)
        for part in parts
        if part.key.startswith("CAP_")
    }
    assert {key: match and match[1] for key, match in letters.items()} == {
        key: "M" if key == "CAP_470U" else "K" for key in letters
    }


def test_a_part_of_another_kind_has_no_such_value() -> None:
    with pytest.raises(ValueError, match="EFUSE_SLEW_RATE has no such value: 10 nF"):
        resistance(Ref.EFUSE_SLEW_RATE)
    with pytest.raises(ValueError, match="INPUT_TVS has no such value"):
        capacitance(Ref.INPUT_TVS)
    with pytest.raises(ValueError, match="copper only"):
        resistance(Ref.UART_PADS)
