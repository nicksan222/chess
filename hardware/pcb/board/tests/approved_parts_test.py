"""The board carries the approved parts of the shared contract, at its places.

The electrical tests read the value of a part from its description in the contract. They
only speak about this board if the same part, with the same value, is placed at that
reference.
"""

from collections.abc import Iterator
from math import isclose

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.power.contract import capacitance, resistance
from pcb.board.tests.reading import placed_parts
from pcb.components.resistors.resistor_33_ohm import Resistor33Ohm
from pcb.harness import Circuit, Placement, Side
from shared.dimensions import STRIP_PLACEMENTS
from shared.electronics.references import ComponentReference as Ref

BOARD = Board()
READERS = {"resistance": resistance, "capacitance": capacitance}


@pytest.mark.parametrize("reference", Ref)
def test_the_approved_part_stands_at_its_place(reference: Ref) -> None:
    part, approved = BOARD.strip_parts[reference], STRIP_PLACEMENTS[reference]
    assert part.placement == Placement(
        approved.x_mm,
        # The harness measures from the middle of the board, 40 mm below the squares'.
        approved.y_mm + 40,
        approved.rotation_degrees,
        Side.BOTTOM if approved.bottom else Side.TOP,
    )
    if approved.part is None:
        assert part.definition.bare_copper
    else:
        product = part.definition.product
        assert (product.key, product.part_number) == (
            approved.part.key,
            approved.part.mpn,
        )


def simulated_values(circuit: Circuit[BoardNet]) -> Iterator[tuple[Ref, str, float]]:
    """The value of every resistor and capacitor of the strip, as its part states it."""
    for part in placed_parts(circuit):
        model = part.simulation_model()
        if part.reference not in set(Ref) or model is None:
            continue
        for parameter in model.parameters:
            if parameter.name in READERS:
                yield Ref(part.reference), parameter.name, parameter.value


def values_that_differ(circuit: Circuit[BoardNet]) -> list[Ref]:
    """Strip parts whose value is not the one that the electrical tests calculate with."""
    return [
        reference
        for reference, kind, value in simulated_values(circuit)
        if not isclose(value, READERS[kind](reference).typical)
    ]


def test_every_value_is_the_one_that_the_electrical_tests_use() -> None:
    # Data sheet section 4 places 25 resistors and 16 capacitors in the strip.
    kinds = [kind for _, kind, _ in simulated_values(BOARD)]
    assert (kinds.count("resistance"), kinds.count("capacitance")) == (25, 16)
    assert not values_that_differ(BOARD)


def test_a_resistor_of_another_value_is_noticed() -> None:
    circuit = Circuit(BoardNet)
    circuit.place(
        Resistor33Ohm,
        reference=Ref.DISPLAY_CLOCK_SERIES.value,
        placement=Placement(0, 0),
        purpose="Series resistor, too small for the screen",
        terminal_a=BoardNet.LCD_SCLK,
        terminal_b=BoardNet.LCD_SCLK_R,
    )
    assert values_that_differ(circuit) == [Ref.DISPLAY_CLOCK_SERIES]
