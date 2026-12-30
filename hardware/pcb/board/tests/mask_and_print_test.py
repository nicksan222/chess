"""Solder mask and print are no finer than PCBWay makes, beside every pad.

KiCad's rule check compares print with print and finds print on a pad, but it says nothing
about a strip of mask that would break off, or about print that nearly touches a pad. The
limits of the shop are in `shop_limits.py`.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

import pcbnew

from pcb.board.shop_limits import (
    MASK_BRIDGE,
    MASK_OPENING,
    PRINT_HEIGHT,
    PRINT_WIDTH,
)
from pcb.board.stackup import STACKUP

# PCBWay names no such gap. Assumed: print may lie this far beside its place.
PRINT_TO_PAD_MM = 0.15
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
        if one.near(other, MASK_BRIDGE.regular_mm - ROUNDING_MM)
        and not one.near(other, 0)
    }


def tight_openings(board: pcbnew.BOARD) -> set[str]:
    """Pads that the mask may cover at the rim. A bare hole has no copper to cover."""
    least = pcbnew.FromMM(MASK_OPENING.regular_mm)
    return {
        f"{footprint.GetReference()}.{pad.GetNumber()}"
        for footprint in board.GetFootprints()
        for pad in footprint.Pads()
        for mask, copper, _ in FACES
        if pad.IsOnLayer(mask)
        and pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH
        and pad.GetSolderMaskExpansion(copper) < least
    }


def fine_print(board: pcbnew.BOARD) -> list[str]:
    """Texts and lines that nobody could read or see."""
    width, height = map(
        pcbnew.FromMM, (PRINT_WIDTH.regular_mm, PRINT_HEIGHT.regular_mm)
    )
    drawn = [*board.GetDrawings()]
    for footprint in board.GetFootprints():
        reference = footprint.Reference()
        drawn += [*footprint.GraphicalItems(), *([reference] * reference.IsVisible())]
    found: list[str] = []
    for item in drawn:
        if item.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS):
            continue
        if isinstance(item, pcbnew.PCB_TEXT):
            if item.GetTextHeight() < height or item.GetTextThickness() < width:
                found.append(item.GetText())
        elif not isinstance(item, pcbnew.PCB_SHAPE) or item.GetWidth() < width:
            found.append(type(item).__name__)
    return found


def print_beside_pads(board: pcbnew.BOARD) -> set[tuple[str, str]]:
    """Print so close to a mask opening that the shop cuts it away, and the pad."""
    return {
        (printed.name, opening.name)
        for mask, copper, silk in FACES
        for openings_of_face in (tuple(openings(board, mask, copper)),)
        for printed in prints(board, silk)
        for opening in openings_of_face
        if printed.near(opening, PRINT_TO_PAD_MM)
    }


def test_the_mask_is_ordered_in_the_colour_of_that_limit() -> None:
    assert STACKUP.mask_color == "Green"


def test_the_finish_is_flat_enough_for_the_finest_contacts() -> None:
    """Tin from a hot bath stands in drops, which bridge or miss the contacts of J5 and J6."""
    assert STACKUP.finish == "ENIG"


def test_solder_mask_and_print_can_be_made(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    assert not thin_webs(board)
    assert not tight_openings(board)
    assert not fine_print(board)
    assert not print_beside_pads(board)


def test_a_thin_web_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    connector = board.FindFootprintByReference("J5")
    assert connector is not None
    for pad in connector.Pads():
        # The lands lie 0.84 mm apart.
        pad.SetLocalSolderMaskMargin(pcbnew.FromMM(0.38))
    assert ("J5.1", "J5.2") in thin_webs(board)


def test_an_opening_without_a_margin_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    fuse = board.FindFootprintByReference("U1")
    assert fuse is not None
    next(iter(fuse.Pads())).SetLocalSolderMaskMargin(0)
    assert len(tight_openings(board)) == 1


def test_fine_print_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    sensor = board.FindFootprintByReference("HS1")
    assert sensor is not None
    height = pcbnew.FromMM(0.7)
    sensor.Reference().SetTextSize(pcbnew.VECTOR2I(height, height))
    assert fine_print(board) == ["HS1"]


def test_print_beside_a_pad_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    sensor = board.FindFootprintByReference("HS1")
    assert sensor is not None
    pad = next(pad for pad in sensor.Pads() if pad.GetNumber() == "3")
    sensor.Reference().SetPosition(pad.GetPosition())
    assert ("HS1", "HS1.3") in print_beside_pads(board)
