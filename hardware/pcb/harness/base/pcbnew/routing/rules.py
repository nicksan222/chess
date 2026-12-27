"""Which copper sizes hold at a place on the board.

KiCad gives an item the rules of a named area only if the item lies wholly inside
it, and gives two items the area's gap only if both do. The router asks the same
questions before it draws, so that its copper passes the rule check. Positions and
boxes are KiCad's own integers, which makes both answers agree at a border.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace

import pcbnew

from ..design_rules import RuleArea
from ..outline import BoardOutline
from ..point import Point
from ..render.units import native_point
from .settings import RoutingSettings

# left, top, right, bottom on KiCad's page, with Y downward
Box = tuple[int, int, int, int]
# KiCad tests round copper as a polygon drawn a little outside the true circle.
_BORDER = pcbnew.FromMM(0.01)


def item_box(item: pcbnew.PAD | pcbnew.PCB_TRACK) -> Box:
    """The extent of a pad's, track's or via's copper."""
    box = item.GetBoundingBox()
    return box.GetLeft(), box.GetTop(), box.GetRight(), box.GetBottom()


@dataclass(frozen=True)
class AreaCopper:
    """One rule area on KiCad's page."""

    box: Box
    settings: RoutingSettings

    def contains(self, box: Box) -> bool:
        return (
            self.box[0] <= box[0]
            and self.box[1] <= box[1]
            and self.box[2] >= box[2]
            and self.box[3] >= box[3]
        )

    def encloses(self, box: Box) -> bool:
        """Whether KiCad will see copper of this extent as inside the area."""
        left, top, right, bottom = box
        return self.contains(
            (left - _BORDER, top - _BORDER, right + _BORDER, bottom + _BORDER)
        )

    def centres(self, size_mm: float) -> Box:
        """Where round copper of this size may be centred and still be enclosed."""
        reach = pcbnew.FromMM(size_mm / 2) + _BORDER
        left, top, right, bottom = self.box
        return left + reach, top + reach, right - reach, bottom - reach


def _is_in(at: pcbnew.VECTOR2I, box: Box) -> bool:
    return box[0] <= at.x <= box[2] and box[1] <= at.y <= box[3]


@dataclass(frozen=True)
class CopperRules:
    """The board's copper sizes and the areas that relax them, as declared.

    Methods take the settings of the net being routed. A net that is wider than
    the board's ordinary track is wide on purpose and keeps its width in an area.
    """

    board: RoutingSettings
    areas: tuple[AreaCopper, ...] = ()

    @classmethod
    def on_page(
        cls,
        board: RoutingSettings,
        areas: tuple[RuleArea, ...],
        outline: BoardOutline,
    ) -> CopperRules:
        """Place board-centred areas on KiCad's page."""
        placed: list[AreaCopper] = []
        for area in areas:
            area.require_on(outline)
            left, bottom, right, top = area.area
            near = native_point(Point(left, top), outline)
            far = native_point(Point(right, bottom), outline)
            sizes = replace(
                board,
                track_width_mm=area.track_width_mm,
                clearance_mm=area.clearance_mm,
                via_diameter_mm=area.via_diameter_mm,
                via_drill_mm=area.via_drill_mm,
            )
            placed.append(AreaCopper((near.x, near.y, far.x, far.y), sizes))
        return cls(board, tuple(placed))

    def inside(self, net: RoutingSettings, area: AreaCopper) -> RoutingSettings:
        """The sizes a net uses where this area's rules hold."""
        width = net.track_width_mm
        if width <= self.board.track_width_mm:
            width = min(width, area.settings.track_width_mm)
        return replace(area.settings, track_width_mm=width)

    def for_track(
        self, net: RoutingSettings, start: pcbnew.VECTOR2I, end: pcbnew.VECTOR2I
    ) -> RoutingSettings:
        for area in reversed(self.areas):
            sizes = self.inside(net, area)
            centres = area.centres(sizes.track_width_mm)
            if _is_in(start, centres) and _is_in(end, centres):
                return sizes
        return net

    def for_via(self, net: RoutingSettings, at: pcbnew.VECTOR2I) -> RoutingSettings:
        for area in reversed(self.areas):
            if _is_in(at, area.centres(area.settings.via_diameter_mm)):
                return self.inside(net, area)
        return net

    def settle_via(
        self, net: RoutingSettings, end: Callable[[float], pcbnew.VECTOR2I]
    ) -> tuple[pcbnew.VECTOR2I, RoutingSettings]:
        """Place a via whose position depends on its own diameter.

        An area's via counts only if it ends up inside the area at that place.
        """
        for area in reversed(self.areas):
            diameter = area.settings.via_diameter_mm
            at = end(diameter)
            sizes = self.for_via(net, at)
            if sizes.via_diameter_mm == diameter:
                return at, sizes
        at = end(net.via_diameter_mm)
        return at, self.for_via(net, at)

    def gap_mm(self, first: Box, second: Box) -> float:
        """The copper gap that KiCad asks for between two items of these extents."""
        for area in reversed(self.areas):
            if area.encloses(first) and area.encloses(second):
                return area.settings.clearance_mm
        return self.board.clearance_mm

    def beside(
        self,
        net: RoutingSettings,
        area: AreaCopper,
        obstacle: pcbnew.PAD | pcbnew.PCB_TRACK,
    ) -> RoutingSettings:
        """The net's sizes in an area, with the gap it must keep to one obstacle.

        Copper in this area may also lie in a larger area around it, whose gap
        then holds for an obstacle between the two borders. A bare hole keeps the
        board's gap: the distance to a hole edge is a rule that no area relaxes.
        """
        bare_hole = (
            isinstance(obstacle, pcbnew.PAD)
            and obstacle.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
        )
        extent = item_box(obstacle)
        gap = next(
            (
                other.settings.clearance_mm
                for other in reversed(self.areas)
                if not bare_hole and other.contains(area.box) and other.encloses(extent)
            ),
            self.board.clearance_mm,
        )
        return replace(self.inside(net, area), clearance_mm=gap)
