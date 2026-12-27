"""The bare copper to measure on, and the marks that the assembly line aligns to."""

from collections.abc import Iterator
from itertools import product
from math import dist

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import OPEN, nets_of, placed_parts, rewire
from pcb.components.connectors.copper_test_pad import CopperTestPadPin
from pcb.harness import Side
from shared.electronics.references import RETIRED_REFERENCES

BOARD = Board()

# Reference, X and Y from the middle of the playing area, net. The places are those of
# the shared contract; each net is one that runs or has a plane beside its pad.
PADS = """
TP8   -152 -228  +3V3
TP9   -147 -228  GND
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


# Assumed: a slipping probe or a clip never joins two pads that are this far apart.
SLIP_MM = 6.0
# The 220 ohm in front of the rocker still lets far too much current into a pin of the Pi.
FIVE_VOLT_NETS = {"VBUS", "+5V", "LED_5V", "ROCKER_SUPPLY", "ROCKER_ON"}


def harmful_slips(board: Board) -> Iterator[tuple[str, str]]:
    """Neighbouring pads that put 5 V on a 3.3 V pin of the Pi when a probe joins them."""
    pins_of_the_pi = set(nets_of(board, "J1").values()) - {"+5V", "GND", OPEN}
    bare = [part for part in placed_parts(board) if part.definition.bare_copper]
    pads = [
        (part.reference, part.net(pin).label, part.pin_position(pin))
        for part in bare
        for pin in part.definition.pin_type
    ]
    for (low, low_net, low_at), (high, high_net, high_at) in product(pads, repeat=2):
        gap_mm = dist((low_at.x_mm, low_at.y_mm), (high_at.x_mm, high_at.y_mm))
        harmful = low_net in pins_of_the_pi and high_net in FIVE_VOLT_NETS
        if harmful and gap_mm < SLIP_MM:
            yield low, high


def test_a_slip_of_the_probe_cannot_put_5_volts_on_the_pi() -> None:
    assert not list(harmful_slips(BOARD))


def test_a_harmful_neighbour_is_found() -> None:
    board = Board()
    pads = {part.reference: part for part in placed_parts(board)}
    rewire(pads["TP9"], {CopperTestPadPin.PAD: BoardNet.THREE_VOLTS_THREE})
    assert list(harmful_slips(board)) == [("TP9", "TP10")]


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
