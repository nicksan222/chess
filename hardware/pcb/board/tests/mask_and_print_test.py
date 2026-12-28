"""Solder mask and print are no finer than JLCPCB makes, beside every pad.

KiCad's rule check compares print with print and finds print on a pad, but it says nothing
about a strip of mask that would break off, or about print that nearly touches a pad.

The limits were read on 2026-12-27 from jlcpcb.com/capabilities/pcb-capabilities.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

import pcbnew

from pcb.board.stackup import STACKUP

# Between two mask openings. This holds for green; black and white need 0.13 mm.
SHOP_MASK_WEB_MM = 0.10
SHOP_PRINT_TO_PAD_MM = 0.15
# KiCad draws the round corners of an opening as straight lines, up to this far off.
ROUNDING_MM = 0.005

FACES = (
    (pcbnew.F_Mask, pcbnew.F_Cu, pcbnew.F_SilkS),
    (pcbnew.B_Mask, pcbnew.B_Cu, pcbnew.B_SilkS),
)


@dataclass(frozen=True)
class Drawn:
    """A shape on the board with the name of its part, and the box around it."""

    name: str
    shape: pcbnew.SHAPE
    left: int
    top: int
    right: int
    bottom: int

    @classmethod
    def of(cls, name: str, shape: pcbnew.SHAPE, box: pcbnew.BOX2I) -> Drawn:
        edges = box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom()
        return cls(name, shape, *edges)

    def near(self, other: Drawn, gap_mm: float) -> bool:
        """Whether the shapes are closer than a gap. Most pairs fail on their boxes."""
        gap = pcbnew.FromMM(gap_mm)
        return (
            self.left <= other.right + gap
            and other.left <= self.right + gap
            and self.top <= other.bottom + gap
            and other.top <= self.bottom + gap
            and self.shape.Collide(other.shape, gap)
        )


def openings(board: pcbnew.BOARD, mask: int, copper: int) -> Iterator[Drawn]:
    """The holes in the solder mask of one face, each around its pad."""
    rounding = pcbnew.FromMM(ROUNDING_MM)
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if pad.IsOnLayer(mask):
                shape = pcbnew.SHAPE_POLY_SET()
                margin = pad.GetSolderMaskExpansion(copper)
                pad.TransformShapeToPolygon(
                    shape, mask, margin, rounding, pcbnew.ERROR_INSIDE
                )
                name = f"{footprint.GetReference()}.{pad.GetNumber()}"
                yield Drawn.of(name, shape, shape.BBox())


def prints(board: pcbnew.BOARD, silk: int) -> Iterator[Drawn]:
    """What is printed on one face: texts and lines of the board, and marks of parts."""
    for item in board.GetDrawings():
        drawn = isinstance(item, pcbnew.PCB_TEXT | pcbnew.PCB_SHAPE)
        if drawn and item.GetLayer() == silk:
            yield Drawn.of("board", item.GetEffectiveShape(), item.GetBoundingBox())
    for footprint in board.GetFootprints():
        reference = footprint.Reference()
        names = (reference,) if reference.IsVisible() else ()
        for item in (*footprint.GraphicalItems(), *names):
            if item.GetLayer() == silk:
                shape = item.GetEffectiveShape()
                yield Drawn.of(footprint.GetReference(), shape, item.GetBoundingBox())


def thin_webs(board: pcbnew.BOARD) -> set[tuple[str, str]]:
    """Neighbouring pads with a strip of mask between them that would break off.

    Openings that touch have no strip between them.
    """
    return {
        (one.name, other.name)
        for mask, copper, _ in FACES
        for one, other in combinations(tuple(openings(board, mask, copper)), 2)
        if one.near(other, SHOP_MASK_WEB_MM - ROUNDING_MM) and not one.near(other, 0)
    }


def print_beside_pads(board: pcbnew.BOARD) -> set[tuple[str, str]]:
    """Print so close to a mask opening that the shop cuts it away, and the pad."""
    return {
        (printed.name, opening.name)
        for mask, copper, silk in FACES
        for openings_of_face in (tuple(openings(board, mask, copper)),)
        for printed in prints(board, silk)
        for opening in openings_of_face
        if printed.near(opening, SHOP_PRINT_TO_PAD_MM)
    }


def test_the_mask_is_ordered_in_the_colour_of_that_limit() -> None:
    assert STACKUP.mask_color == "Green"


def test_the_finish_is_flat_enough_for_the_finest_contacts() -> None:
    """Tin from a hot bath stands in drops, which bridge or miss the contacts of J5 and J6."""
    assert STACKUP.finish == "ENIG"


def test_solder_mask_and_print_can_be_made(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    assert not thin_webs(board)
    assert not print_beside_pads(board)


def test_a_thin_web_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    connector = board.FindFootprintByReference("J5")
    assert connector is not None
    for pad in connector.Pads():
        pad.SetLocalSolderMaskMargin(pcbnew.FromMM(0.06))
    assert ("J5.1", "J5.2") in thin_webs(board)


def test_print_beside_a_pad_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    sensor = board.FindFootprintByReference("HS1")
    assert sensor is not None
    pad = next(pad for pad in sensor.Pads() if pad.GetNumber() == "3")
    sensor.Reference().SetPosition(pad.GetPosition())
    assert ("HS1", "HS1.3") in print_beside_pads(board)
