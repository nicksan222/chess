"""Require every power or ground plane to be filled, and whole unless declared."""

from collections.abc import Iterable
from dataclasses import dataclass

import pcbnew

from pcb.harness import CopperLayer, Net
from pcb.harness.base.pcbnew.render.route import LAYER_IDS

from .net_copper import ARC_ERROR_NM, layer_copper, place, pour_zones


@dataclass(frozen=True)
class SplitPlane:
    """A plane that is in several pieces on purpose, and why that is harmless."""

    net: Net
    layer: CopperLayer
    pieces: int
    reason: str

    def __post_init__(self) -> None:
        if self.pieces < 2 or not self.reason.strip():
            raise ValueError("a split plane needs two or more pieces and a reason")


def check_planes(board: pcbnew.BOARD, split: tuple[SplitPlane, ...] = ()) -> None:
    """Compare the pieces of each filled plane with the shapes that were drawn.

    A net may have any number of planes, on one layer or on several. Each drawn
    shape must be filled with one piece of copper. Two pieces that a pad, via or
    track of the net joins on that layer are one piece; two that are joined only
    through another layer are not, because the current has to leave the plane.
    A declared split that is not there is an error too: it would hide a later one.
    """
    allowed = {(plane.net.label, LAYER_IDS[plane.layer]): plane for plane in split}
    if len(allowed) != len(split):
        raise ValueError("each plane needs one split declaration")
    names = {number: layer for layer, number in LAYER_IDS.items()}
    drawn: dict[tuple[str, int], list[pcbnew.ZONE]] = {}
    for zone in pour_zones(board):
        drawn.setdefault((zone.GetNetname(), zone.GetLayer()), []).append(zone)
    if missing := allowed.keys() - drawn.keys():
        raise ValueError(f"split planes that do not exist: {sorted(missing)}")
    problems: list[str] = []
    for key, zones in drawn.items():
        net, layer = key
        pieces = _pieces(board, zones)
        plane = allowed.get(key)
        expected = plane.pieces if plane is not None else _shapes(zones)
        if len(pieces) != expected:
            where = ", ".join(place(board, piece) for piece in pieces[:5])
            problems.append(
                f"{net} plane on {names[layer]} is in {len(pieces)} pieces, "
                f"{expected} declared: {where or 'no copper'}"
            )
    if problems:
        raise ValueError("; ".join(problems))


def _shapes(zones: Iterable[pcbnew.ZONE]) -> int:
    """How many separate shapes these zones draw together."""
    outlines = pcbnew.SHAPE_POLY_SET()
    for zone in zones:
        outlines.Append(zone.Outline())
    outlines.Simplify()
    return outlines.OutlineCount()


def _pieces(board: pcbnew.BOARD, zones: list[pcbnew.ZONE]) -> list[pcbnew.VECTOR2I]:
    """A point of each separate piece of plane copper, the smallest piece first.

    Copper of the net that no fill touches, such as a lone pad, is not a piece of
    the plane.
    """
    net, layer = zones[0].GetNetname(), zones[0].GetLayer()
    copper = layer_copper(board, net, layer)
    pieces = {
        index
        for start in _fill_starts(zones, layer)
        for index in range(copper.OutlineCount())
        if copper.Contains(start, index, ARC_ERROR_NM)
    }
    outlines = sorted(
        (copper.Outline(index) for index in pieces), key=lambda outline: outline.Area()
    )
    return [pcbnew.VECTOR2I(outline.CPoint(0)) for outline in outlines]


def _fill_starts(zones: list[pcbnew.ZONE], layer: int) -> list[pcbnew.VECTOR2I]:
    """One corner of every separate outline that KiCad filled."""
    fills = [zone.GetFilledPolysList(layer) for zone in zones]
    return [
        pcbnew.VECTOR2I(fill.Outline(index).CPoint(0))
        for fill in fills
        for index in range(fill.OutlineCount())
    ]
