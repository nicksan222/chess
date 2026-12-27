"""A rounded rectangle and the distances that keep parts and copper out of it.

Openings, no-copper areas and the clear circle around a screw head all share this
shape: a plain rectangle has a corner radius of zero, a circle is a square whose
corner radius is half its side. One distance rule therefore serves every check.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import pairwise
from typing import Self

from .point import Point

# KiCad stores positions in nanometres, so a closer answer would mean nothing.
_RESOLUTION_MM = 1e-6
_STEPS_PER_CORNER = 32


@dataclass(frozen=True, slots=True)
class Region:
    """An axis-aligned rectangle with rounded corners, in board millimetres."""

    center: Point
    width_mm: float
    height_mm: float
    corner_radius_mm: float

    def __post_init__(self) -> None:
        """Reject spans and corners that enclose no area or cannot be drawn."""
        if any(
            not math.isfinite(value) or value <= 0
            for value in (self.width_mm, self.height_mm)
        ):
            raise ValueError("region spans must be finite and positive")
        if not 0 <= self.corner_radius_mm <= min(self.width_mm, self.height_mm) / 2:
            raise ValueError("region corner radius must fit within half its short side")

    @classmethod
    def circle(cls, center: Point, diameter_mm: float) -> Self:
        """A round region of the given diameter."""
        return cls(center, diameter_mm, diameter_mm, diameter_mm / 2)

    def corners(self) -> tuple[Point, ...]:
        """The sharp corners of the enclosing rectangle, in drawing order."""
        x, y = self.width_mm / 2, self.height_mm / 2
        return tuple(
            Point(self.center.x_mm + dx, self.center.y_mm + dy)
            for dx, dy in ((-x, -y), (x, -y), (x, y), (-x, y))
        )

    def polygon(self) -> tuple[Point, ...]:
        """Vertices of a polygon that contains the region, for tools without arcs.

        Each corner arc is replaced by the tangents around it, so the polygon is a
        few micrometres larger and never smaller.
        """
        radius = self.corner_radius_mm
        if radius == 0:
            return self.corners()
        step = math.radians(90 / _STEPS_PER_CORNER)
        x, y = self.width_mm / 2 - radius, self.height_mm / 2 - radius
        return tuple(
            Point(
                self.center.x_mm + dx + radius / math.cos(step / 2) * math.cos(angle),
                self.center.y_mm + dy + radius / math.cos(step / 2) * math.sin(angle),
            )
            for quarter, (dx, dy) in enumerate(((x, y), (-x, y), (-x, -y), (x, -y)))
            for index in range(_STEPS_PER_CORNER)
            for angle in (math.radians(90 * quarter) + (index + 0.5) * step,)
        )

    def distance(self, point: Point) -> float:
        """Signed distance from the edge: positive outside, negative inside."""
        radius = self.corner_radius_mm
        x = abs(point.x_mm - self.center.x_mm) - (self.width_mm / 2 - radius)
        y = abs(point.y_mm - self.center.y_mm) - (self.height_mm / 2 - radius)
        return math.hypot(max(x, 0.0), max(y, 0.0)) + min(max(x, y), 0.0) - radius

    def segment_distance(self, start: Point, end: Point) -> float:
        """Smallest signed distance along a straight line between two points.

        The region is convex, so the distance falls and then rises along any line.
        Narrowing the interval by thirds always keeps the closest approach.
        """

        def along(fraction: float) -> float:
            return self.distance(
                Point(
                    start.x_mm + (end.x_mm - start.x_mm) * fraction,
                    start.y_mm + (end.y_mm - start.y_mm) * fraction,
                )
            )

        length = math.hypot(end.x_mm - start.x_mm, end.y_mm - start.y_mm)
        low, high = 0.0, 1.0
        while (high - low) * length > _RESOLUTION_MM:
            third = (high - low) / 3
            if along(low + third) <= along(high - third):
                high -= third
            else:
                low += third
        return min(along(0.0), along((low + high) / 2), along(1.0))

    def overlaps(self, corners: tuple[Point, ...]) -> bool:
        """Whether a polygon shares area with the region; a shared edge does not count."""
        if self._is_beside(corners):
            return False
        edges = tuple(pairwise((*corners, corners[0])))
        return _encloses(edges, self.center) or any(
            self.segment_distance(start, end) < -_RESOLUTION_MM for start, end in edges
        )

    def _is_beside(self, corners: tuple[Point, ...]) -> bool:
        """Whether a polygon lies wholly past one side, which most of them do."""
        across = [corner.x_mm - self.center.x_mm for corner in corners]
        along = [corner.y_mm - self.center.y_mm for corner in corners]
        return any(
            min(offsets) >= span / 2 or max(offsets) <= -span / 2
            for offsets, span in ((across, self.width_mm), (along, self.height_mm))
        )


def enclosed_area(corners: tuple[Point, ...]) -> float:
    """Area of a polygon that does not cross itself, whichever way it is drawn."""
    return (
        abs(
            sum(
                start.x_mm * end.y_mm - end.x_mm * start.y_mm
                for start, end in pairwise((*corners, corners[0]))
            )
        )
        / 2
    )


def _encloses(edges: tuple[tuple[Point, Point], ...], point: Point) -> bool:
    """Count the edges a ray towards positive X crosses; an odd number is inside."""
    inside = False
    for start, end in edges:
        if (start.y_mm > point.y_mm) == (end.y_mm > point.y_mm):
            continue
        fraction = (point.y_mm - start.y_mm) / (end.y_mm - start.y_mm)
        if start.x_mm + (end.x_mm - start.x_mm) * fraction > point.x_mm:
            inside = not inside
    return inside
