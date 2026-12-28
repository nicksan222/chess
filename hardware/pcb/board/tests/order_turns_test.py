"""The order files put every polar part of this board on its own copper, the right way round.

JLCPCB sets its own drawing of the ordered code where `positions.csv` says. The drawings
were read by hand in `library_drawing_test.py`, which tries every kind of part on both
faces. Here the real board is ordered, with every place and turn that it uses.
"""

from collections.abc import Mapping
from dataclasses import replace

import pytest

from pcb.board.board import Board
from pcb.components.library_drawing_test import (
    DRAWINGS,
    Drawing,
    PlacedParts,
    is_polar,
    pads_beside_their_copper,
)
from pcb.harness.base.pcbnew.render.assembly_test import placed_by_kicad
from pcb.harness.base.pcbnew.render.bom import bought_parts, lcsc_code, lcsc_source
from shared.components import COMPONENTS

BOARD = Board()
EXPANDERS = {"U1", "U2", "U3", "U4", "U70", "U71", "U72", "U73"}


@pytest.fixture(scope="module")
def placed() -> PlacedParts:
    return placed_by_kicad(BOARD)


def polar_parts() -> dict[str, str]:
    """The order code of every part that must not lie turned, by reference."""
    specs = {
        part.reference: COMPONENTS[part.definition.product.key]
        for part in bought_parts(BOARD)
    }
    return {
        reference: lcsc_code(spec)
        for reference, spec in specs.items()
        if is_polar(spec)
    }


def wrongly_ordered(
    placed: PlacedParts, drawings: Mapping[str, Drawing] = DRAWINGS
) -> dict[str, str]:
    """Every polar part that would miss its copper, or whose drawing nobody read."""
    found: dict[str, str] = {}
    for reference, code in polar_parts().items():
        if code not in drawings:
            found[reference] = f"nobody read the drawing of {code}"
        elif misses := pads_beside_their_copper(reference, drawings[code], placed):
            found[reference] = f"{code} misses its pads by {misses} mm"
    return found


def test_every_polar_part_lands_on_its_own_copper(placed: PlacedParts) -> None:
    # 64 LEDs, 64 sensors, 8 expanders, 4 other chips, D1, 2 large capacitors and 4
    # connectors.
    assert len(polar_parts()) == 64 + 64 + 8 + 4 + 1 + 2 + 4
    assert not wrongly_ordered(placed)


@pytest.mark.parametrize(
    ("key", "substitute", "references"),
    [("TCA9554", "C17230", EXPANDERS), ("TOUCH_ESD_ARRAY", "C7420376", {"U77"})],
)
def test_a_substitute_with_the_turn_of_the_approved_part_is_found(
    placed: PlacedParts,
    monkeypatch: pytest.MonkeyPatch,
    key: str,
    substitute: str,
    references: set[str],
) -> None:
    """JLCPCB draws both a quarter turn away, so a new code alone is not enough."""
    spec = COMPONENTS[key]
    other = replace(lcsc_source(spec), order_code=substitute)
    changed = replace(spec, sourcing=replace(spec.sourcing, sources=(other,)))
    monkeypatch.setitem(COMPONENTS, key, changed)
    assert wrongly_ordered(placed).keys() == references


def test_a_part_whose_drawing_nobody_read_is_found(placed: PlacedParts) -> None:
    known = {code: pads for code, pads in DRAWINGS.items() if code != "C364296"}
    assert wrongly_ordered(placed, known) == {
        "D1": "nobody read the drawing of C364296"
    }
