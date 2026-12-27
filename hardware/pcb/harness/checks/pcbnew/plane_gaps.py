"""Find slits inside the copper of one net that are too narrow to be made.

KiCad compares only copper of different nets. Where the web between two clearances is
narrower than the plane may be, the filler cuts it and rounds off both ends, which can
stop a few micrometres short of each other. Etching may open or close such a gap. The net
is joined either way, but the current takes another path, and no calculation knows which.
"""

import math
from collections import Counter
from collections.abc import Iterator

import pcbnew

from pcb.harness.base.pcbnew.render.route import LAYER_IDS

from .net_copper import ARC_ERROR_NM, layer_copper, place, pour_zones

# How far to look past the edge of a filled gap for the copper on its sides.
_TOUCH_NM = 2 * ARC_ERROR_NM


def check_plane_gaps(board: pcbnew.BOARD, narrowest_mm: float) -> None:
    """Reject any gap below ``narrowest_mm`` between two edges of one net's copper.

    Every layer on which the net has a plane is examined, with its pads, tracks and
    vias. A gap that only tapers to a point is an inside corner, not a slit.
    """
    if not math.isfinite(narrowest_mm) or narrowest_mm <= 0:
        raise ValueError("a plane needs a real width as its narrowest gap")
    names = {number: layer for layer, number in LAYER_IDS.items()}
    planes = {(zone.GetNetname(), zone.GetLayer()) for zone in pour_zones(board)}
    problems: list[str] = []
    for net, layer in sorted(planes):
        slits = tuple(_slits(layer_copper(board, net, layer), narrowest_mm))
        if slits:
            where = ", ".join(place(board, at) for at in slits[:5])
            problems.append(
                f"{net} on {names[layer]} has a gap under {narrowest_mm:g} mm "
                f"at {len(slits)} places: {where}"
            )
    if problems:
        raise ValueError("; ".join(problems))


def _slits(
    copper: pcbnew.SHAPE_POLY_SET, narrowest_mm: float
) -> Iterator[pcbnew.VECTOR2I]:
    """The middle of every gap that closes when the copper grows from both sides."""
    gaps = _closed_gaps(copper, pcbnew.FromMM(narrowest_mm))
    # One operation on all gaps at once: each costs as much as the whole plane.
    sides = pcbnew.SHAPE_POLY_SET(gaps)
    sides.Inflate(_TOUCH_NM, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ARC_ERROR_NM)
    sides.BooleanIntersection(copper)
    touches = Counter(
        index
        for side in range(sides.OutlineCount())
        for index in range(gaps.OutlineCount())
        if gaps.Contains(sides.Outline(side).CPoint(0), index, 2 * _TOUCH_NM)
    )
    for index, count in sorted(touches.items()):
        if count > 1:
            yield gaps.Outline(index).BBox().GetCenter()


def _closed_gaps(
    copper: pcbnew.SHAPE_POLY_SET, narrowest_nm: int
) -> pcbnew.SHAPE_POLY_SET:
    """What fills up when the copper grows by half a gap and shrinks back again."""
    grown = pcbnew.SHAPE_POLY_SET(copper)
    for amount in (narrowest_nm // 2, -(narrowest_nm // 2)):
        grown.Inflate(amount, pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ARC_ERROR_NM)
    grown.BooleanSubtract(copper)
    gaps = pcbnew.SHAPE_POLY_SET()
    for index in range(grown.OutlineCount()):
        gap = grown.Outline(index)
        # Arcs drawn again never meet the old ones exactly; that leaves thin slivers.
        if gap.Area() > narrowest_nm * _TOUCH_NM:
            gaps.AddOutline(gap)
    return gaps
