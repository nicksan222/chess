"""Clip narrow package copper to its declared courtyard margin."""

from enum import StrEnum

import pcbnew

from ...component import BoardComponent
from ..package_copper import PackageClearance
from . import copper
from .rules import Box, CopperRules


def courtyard(footprint: pcbnew.FOOTPRINT) -> Box:
    """The extent of a footprint's courtyard on the face it is placed on."""
    layer = pcbnew.B_CrtYd if footprint.IsFlipped() else pcbnew.F_CrtYd
    points = [
        p
        for shape in footprint.GraphicalItems()
        if shape.GetLayer() == layer
        for p in (shape.GetStart(), shape.GetEnd())
    ]
    xs, ys = [p.x for p in points], [p.y for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def _grown(box: Box, by: int) -> Box:
    left, top, right, bottom = box
    return left - by, top - by, right + by, bottom + by


def _clip(
    start: pcbnew.VECTOR2I, end: pcbnew.VECTOR2I, box: Box
) -> tuple[float, float] | None:
    """Liang-Barsky: the parameter span of start->end inside `box`, if any."""
    t0, t1 = 0.0, 1.0
    dx, dy = end.x - start.x, end.y - start.y
    left, top, right, bottom = box
    for p, q in (
        (-dx, start.x - left),
        (dx, right - start.x),
        (-dy, start.y - top),
        (dy, bottom - start.y),
    ):
        if p == 0:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
    return (t0, t1) if t0 <= t1 else None


def _along(start: pcbnew.VECTOR2I, end: pcbnew.VECTOR2I, t: float) -> pcbnew.VECTOR2I:
    """The point at fraction `t` (0-1) along the segment start->end."""
    return pcbnew.VECTOR2I(
        round(start.x + t * (end.x - start.x)), round(start.y + t * (end.y - start.y))
    )


def stub_pieces(
    footprint: pcbnew.FOOTPRINT,
    rule: PackageClearance,
    start: pcbnew.VECTOR2I,
    end: pcbnew.VECTOR2I,
) -> tuple[tuple[pcbnew.VECTOR2I, pcbnew.VECTOR2I], ...]:
    """Cut a stub where it leaves the margin in which narrow copper is allowed.

    The first piece may be narrow; a second one, if any, lies outside.
    """
    escape = _grown(courtyard(footprint), pcbnew.FromMM(rule.escape_margin_mm))
    inside = _clip(start, end, escape)
    if inside is None or inside[1] >= 1.0:
        return ((start, end),)
    border = _along(start, end, inside[1])
    return ((start, border), (border, end))


def split_package_escapes(
    board: pcbnew.BOARD, component: BoardComponent[StrEnum], rules: CopperRules
) -> None:
    """Limit a package's narrow copper exception to its courtyard escape margin."""
    rule = component.definition.routing.clearance
    if rule is None:
        return
    footprint = board.FindFootprintByReference(component.reference)
    if footprint is None:
        raise ValueError("the package clearance needs its footprint")
    layer = pcbnew.B_Cu if footprint.IsFlipped() else pcbnew.F_Cu
    package = courtyard(footprint)
    escape = _grown(package, pcbnew.FromMM(rule.escape_margin_mm))
    for track in list(board.GetTracks()):
        if isinstance(track, pcbnew.PCB_VIA) or track.GetLayer() != layer:
            continue
        start, end = track.GetStart(), track.GetEnd()
        touching = _grown(package, track.GetWidth() // 2)
        inside = _clip(start, end, escape)
        if _clip(start, end, touching) is None or inside is None:
            continue
        t0, t1 = inside
        if t0 <= 0.0 and t1 >= 1.0:
            continue

        net, width = track.GetNet(), pcbnew.ToMM(track.GetWidth())
        board.Remove(track)
        cut0, cut1 = _along(start, end, t0), _along(start, end, t1)
        copper.add_trace(board, net, cut0, cut1, layer=layer, width=width)
        for a, b, needed in ((start, cut0, t0 > 0.0), (cut1, end, t1 < 1.0)):
            if needed:
                outer = max(width, rules.for_track(rules.board, a, b).track_width_mm)
                copper.add_trace(board, net, a, b, layer=layer, width=outer)
