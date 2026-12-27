"""Draw copper planes, and the rule areas that keep copper out.

KiCad stores both as zones: a plane is filled with copper of one net, a rule area
stays empty and forbids other copper. KiCad's plane filler, its design-rule check
and the harness router all obey the same rule areas.
"""

from __future__ import annotations

import math
from itertools import combinations

import pcbnew

from ...net import Net
from ..layout import BoardLayout, ClearArea, Plane
from ..outline import BoardOutline
from ..point import Point
from .route import LAYER_IDS
from .units import native_point

# KiCad stores nanometres, so a smaller overrun would not be drawn.
_ROUNDING_MM = 1e-6


def render_planes[BoardNet: Net](
    board: pcbnew.BOARD, layout: BoardLayout[BoardNet], outline: BoardOutline
) -> None:
    """Add every plane, empty until the finished board is filled."""
    drawn: list[tuple[Plane[BoardNet], pcbnew.ZONE]] = []
    for plane in layout.planes:
        if (
            not 0 < plane.inset_mm < min(outline.width_mm, outline.height_mm) / 2
            or not math.isfinite(plane.clearance_mm)
            or plane.clearance_mm <= 0
        ):
            raise ValueError("plane inset and clearance must fit the board")
        if not 0 < plane.minimum_width_mm < math.inf:
            raise ValueError("plane needs a real width as its minimum")
        zone = pcbnew.ZONE(board)
        net = board.FindNet(plane.net.label)
        if net is None:
            raise ValueError(f"plane has no component connection: {plane.net.label}")
        zone.SetNet(net)
        zone.SetLayer(LAYER_IDS[plane.layer])
        zone.SetLocalClearance(pcbnew.FromMM(plane.clearance_mm))
        zone.SetMinThickness(pcbnew.FromMM(plane.minimum_width_mm))
        if plane.priority:
            zone.SetAssignedPriority(plane.priority)
        _draw_polygon(zone, _plane_corners(plane, outline), outline)
        if zone.Outline().IsSelfIntersecting():
            raise ValueError(f"{_name(plane)}: polygon crosses itself")
        drawn.append((plane, zone))
        board.Add(zone)
    for (plane, zone), (other, other_zone) in combinations(drawn, 2):
        if (
            plane.net is not other.net
            and plane.layer is other.layer
            and plane.priority == other.priority
            and _share_area(zone, other_zone)
        ):
            raise ValueError(
                f"{_name(plane)} overlaps {_name(other)} at the same priority"
            )


def render_rule_areas[BoardNet: Net](
    board: pcbnew.BOARD, layout: BoardLayout[BoardNet], outline: BoardOutline
) -> None:
    """Add one rule area for each area without copper."""
    for keepout in layout.keepouts:
        _require_on_board(keepout.name, keepout.region().corners(), outline)
    declared = {keepout.name for keepout in layout.keepouts}
    for area in layout.clear_areas():
        zone = pcbnew.ZONE(board)
        zone.SetIsRuleArea(True)
        zone.SetZoneName(area.name)
        zone.SetLayerSet(_layers(area, layout.copper_layers))
        zone.SetDoNotAllowTracks(True)
        zone.SetDoNotAllowVias(True)
        zone.SetDoNotAllowCopperPour(True)
        # A screw hole and a fiducial are pads inside their own area, which KiCad
        # would report. Other pads there are refused when the board is rendered.
        zone.SetDoNotAllowPads(area.name in declared)
        zone.SetDoNotAllowFootprints(False)
        _draw_polygon(zone, area.region.polygon(), outline)
        board.Add(zone)


def _plane_corners[BoardNet: Net](
    plane: Plane[BoardNet], outline: BoardOutline
) -> tuple[Point, ...]:
    """The declared polygon, or the board less its inset."""
    if plane.polygon:
        _require_on_board(f"{_name(plane)}: polygon", plane.polygon, outline)
        return plane.polygon
    x = outline.width_mm / 2 - plane.inset_mm
    y = outline.height_mm / 2 - plane.inset_mm
    return (Point(-x, -y), Point(x, -y), Point(x, y), Point(-x, y))


def _require_on_board(
    name: str, corners: tuple[Point, ...], outline: BoardOutline
) -> None:
    """Refuse a shape measured from another origin, which KiCad would accept."""
    if any(outline.edge_margin(corner) < -_ROUNDING_MM for corner in corners):
        raise ValueError(f"{name} leaves the board")


def _draw_polygon(
    zone: pcbnew.ZONE, corners: tuple[Point, ...], outline: BoardOutline
) -> None:
    zone.Outline().NewOutline()
    for corner in corners:
        position = native_point(corner, outline)
        zone.Outline().Append(position.x, position.y)


def _layers(area: ClearArea, copper_layers: int) -> pcbnew.LSET:
    if not area.layers:
        return pcbnew.LSET.AllCuMask(copper_layers)
    layers = pcbnew.LSET()
    for layer in area.layers:
        layers.AddLayer(LAYER_IDS[layer])
    return layers


def _share_area(zone: pcbnew.ZONE, other: pcbnew.ZONE) -> bool:
    shared = pcbnew.SHAPE_POLY_SET(zone.Outline())
    shared.BooleanIntersection(other.Outline())
    return shared.Area() > 0


def _name[BoardNet: Net](plane: Plane[BoardNet]) -> str:
    return f"{plane.net.label} plane on {plane.layer.value}"
