"""Pin 1 of every part on the underside, seen from above.

A part under the board is mirrored for anyone who looks from the top. With pin 1 at the
wrong end the cable, the Pi or the capacitor is connected back to front.
"""

import pytest

from pcb.board.board import Board
from pcb.board.tests.reading import placed_parts
from pcb.harness import Side
from shared.electronics.references import ComponentReference as Ref

BOARD = Board()

# From the middle of the playing area, as in data sheet section 4.
FIRST_PIN_MM = {
    # Pin n of the socket: x = 147.13 - 2.54 * ((n - 1) div 2), odd pins at y -230.73.
    Ref.HOST_GPIO_HEADER: (147.13, -230.73),
    # Contact 1 is the front one: 8.5 steps of 0.5 mm before the middle, y -200.
    Ref.DISPLAY_CONNECTOR: (56.5, -204.25),
    # A1 is 3.2 mm from the middle, x -75. Seen from above, row A counts towards -X.
    Ref.POWER_INPUT: (-71.8, -232.925),
    # The posts stand 1.25 mm from the middle, x -131; the supply towards +X.
    Ref.ROCKER_HEADER: (-129.75, -214.475),
    # The positive lead is 1.75 mm from the middle of the can, towards +X.
    Ref.FIVE_VOLT_BULK: (-86.25, -212.0),
    Ref.LED_BULK: (-102.25, -182.0),
}


@pytest.mark.parametrize("reference", FIRST_PIN_MM)
def test_the_first_pin_lies_here(reference: Ref) -> None:
    part = BOARD.strip_parts[reference]
    first = part.pin_position(next(iter(part.definition.pin_type)))
    assert (round(first.x_mm, 3), round(first.y_mm - 40, 3)) == (
        FIRST_PIN_MM[reference]
    )


def test_no_other_part_is_on_the_underside() -> None:
    underside = {
        part.reference
        for part in placed_parts(BOARD)
        if part.placement.side is Side.BOTTOM
    }
    assert underside == {reference.value for reference in FIRST_PIN_MM}
