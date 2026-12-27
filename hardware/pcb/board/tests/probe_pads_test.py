"""The bare copper to measure on, and the marks that the assembly line aligns to."""

from pcb.board.board import Board
from pcb.board.tests.reading import nets_of, placed_parts
from pcb.harness import Side
from shared.electronics.base import RETIRED_REFERENCES

BOARD = Board()

# Reference, X and Y from the middle of the playing area, net. The places are those of
# the shared contract; each net is one that runs or has a plane beside its pad.
PADS = """
TP8   -152 -228  GND
TP9   -147 -228  +3V3
TP10  -142 -228  +5V
TP11  -137 -228  ROCKER_ON
TP12  -132 -228  ROCKER_SUPPLY
TP13  -127 -228  VBUS
TP14   -91 -172  LED_5V
TP15   -91 -176  +5V
TP16   -91 -180  GND
TP17   -62 -212  EFUSE_FAULT_N
TP18   -62 -216  +5V
TP19    80 -167  +3V3
"""


def test_every_pad_lies_where_its_net_is_at_hand() -> None:
    placed = {
        part.reference: (
            (part.placement.x_mm, part.placement.y_mm - 40),
            nets_of(BOARD, part.reference)["1"],
        )
        for part in placed_parts(BOARD)
        if part.reference.startswith("TP")
    }
    assert placed == {
        reference: ((float(x), float(y)), net)
        for reference, x, y, net in map(str.split, PADS.strip().splitlines())
    }


def test_no_part_uses_a_retired_reference() -> None:
    assert not RETIRED_REFERENCES & {part.reference for part in placed_parts(BOARD)}


def test_three_alignment_marks_lie_on_each_side() -> None:
    marks = {
        (mark.side, mark.center.x_mm, mark.center.y_mm - 40, mark.copper_mm)
        for mark in BOARD.layout.fiducials
    }
    # Data sheet section 4. Three marks in an L, so a turned board is noticed.
    assert marks == {
        (side, x, y, 1.0)
        for side in Side
        for x, y in ((-155, -233), (155, -170), (-155, 155))
    }
    assert {mark.mask_mm for mark in BOARD.layout.fiducials} == {2.0}
