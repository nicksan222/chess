"""Keep declared copper away from board edges, openings and no-copper areas.

These are the limits that a declaration can break on its own, whatever other
copper is on the board. Clearance between nets needs KiCad's rule check.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..circuit import Circuit
from ..net import Net
from .layout import BoardLayout, ClearArea
from .outline import BoardOutline
from .point import Point
from .route import CopperLayer, Trace, Via

# KiCad stores nanometres, so routed copper returns with that much rounding.
_ROUNDING_MM = 1e-6


@dataclass(frozen=True, slots=True)
class CopperLimits:
    """Where copper may lie on one board, checked one item at a time."""

    outline: BoardOutline
    edge_clearance_mm: float
    areas: tuple[ClearArea, ...]

    @classmethod
    def of[BoardNet: Net](
        cls, outline: BoardOutline, layout: BoardLayout[BoardNet]
    ) -> CopperLimits:
        """Collect the limits that a board's outline and layout declare."""
        return cls(outline, layout.edge_clearance_mm or 0.0, layout.clear_areas())

    def check_track[BoardNet: Net](self, track: Trace[BoardNet]) -> None:
        """Reject a track that comes too close to an edge or crosses a clear area."""
        start, end, reach = track.start, track.end, track.width_mm / 2
        name = f"{track.net.label} track at {_place(start)}"
        if self._is_near_edge(start, end, reach):
            self._require_margin(name, self.outline.track_margin(start, end) - reach)
        for area in self._near(start, end, reach):
            if (
                area.covers(track.layer)
                and area.region.segment_distance(start, end) < reach - _ROUNDING_MM
            ):
                _reject(name, area)

    def check_via[BoardNet: Net](self, via: Via[BoardNet]) -> None:
        """Reject a via too close to an edge or inside a clear area of any layer.

        A through via leaves copper on every layer, so one closed layer is enough.
        """
        reach = via.diameter_mm / 2
        name = f"{via.net.label} via at {_place(via.center)}"
        self._require_margin(name, self.outline.copper_margin(via.center) - reach)
        for area in self.areas:
            if area.region.distance(via.center) < reach - _ROUNDING_MM:
                _reject(name, area)

    def check_land(
        self, name: str, corners: tuple[Point, ...], layers: tuple[CopperLayer, ...]
    ) -> None:
        """Reject a solder land that breaks the same limits, given as a polygon."""
        first = corners[0]
        reach = max(_length(first, corner) for corner in corners)
        if self._is_near_edge(first, first, reach):
            edges = zip(corners, (*corners[1:], corners[0]), strict=True)
            self._require_margin(
                name, min(self.outline.track_margin(start, end) for start, end in edges)
            )
        for area in self._near(first, first, reach):
            if any(area.covers(layer) for layer in layers) and area.region.overlaps(
                corners
            ):
                _reject(name, area)

    def _is_near_edge(self, start: Point, end: Point, reach_mm: float) -> bool:
        """Whether something this far around a line could break the edge clearance."""
        middle, radius = _circle_around(start, end, reach_mm)
        return self.outline.copper_margin(middle) - radius < self.edge_clearance_mm

    def _near(self, start: Point, end: Point, reach_mm: float) -> tuple[ClearArea, ...]:
        """The areas that something this far around a line could touch."""
        middle, radius = _circle_around(start, end, reach_mm)
        return tuple(
            area for area in self.areas if area.region.distance(middle) < radius
        )

    def _require_margin(self, name: str, margin_mm: float) -> None:
        if margin_mm < self.edge_clearance_mm - _ROUNDING_MM:
            raise ValueError(
                f"{name}: copper leaves {margin_mm:.3f} mm to a board edge or "
                f"opening, {self.edge_clearance_mm:.3f} mm is required"
            )


def check_copper_limits[BoardNet: Net](
    circuit: Circuit[BoardNet], outline: BoardOutline
) -> None:
    """Check every declared track and via; pads are checked once KiCad has them."""
    limits = CopperLimits.of(outline, circuit.layout)
    for track in circuit.traces():
        limits.check_track(track)
    for via in circuit.vias():
        limits.check_via(via)


def _reject(name: str, area: ClearArea) -> None:
    raise ValueError(f"{name}: copper is not allowed in {area.name}")


def _circle_around(start: Point, end: Point, reach_mm: float) -> tuple[Point, float]:
    """Centre and radius of a circle that holds everything this far around a line.

    Most copper is far from every limit, and one distance from the middle of this
    circle shows that much sooner than the closest approach of the line itself.
    """
    middle = Point((start.x_mm + end.x_mm) / 2, (start.y_mm + end.y_mm) / 2)
    return middle, _length(start, end) / 2 + reach_mm


def _length(start: Point, end: Point) -> float:
    return math.hypot(end.x_mm - start.x_mm, end.y_mm - start.y_mm)


def _place(point: Point) -> str:
    return f"({point.x_mm:.2f}, {point.y_mm:.2f})"
