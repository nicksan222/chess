"""The physical board edge, its openings, and what must stay clear of both.

This module describes the board boundary in the same centre-origin millimetres
used by the authoring contracts. The renderer later turns it into KiCad
``Edge.Cuts`` graphics; the dataclasses themselves are tool-independent.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from typing import cast

from ..geometry import Courtyard, Placement, Side
from .point import Point
from .region import Region

# A part placed exactly at the limit must not fail on a binary fraction.
_ROUNDING_MM = 1e-9
# Openings closer than this leave nothing between them that could be made, and
# KiCad would join their edges into a loop that does not close.
_TOUCHING_MM = 0.001


@dataclass(frozen=True, slots=True)
class Cutout(Region):
    """An opening milled through the whole board, in board coordinates.

    The corner radius is part of the declaration because a round cutter cannot
    leave a square inside corner.
    """

    def __post_init__(self) -> None:
        """Require a shape a milling cutter can produce."""
        Region.__post_init__(self)
        if self.corner_radius_mm == 0:
            raise ValueError("board opening needs a positive corner radius")


@dataclass(frozen=True, slots=True)
class BoardOutline:
    """A positive rectangular PCB centred on the design origin.

    ``width_mm`` and ``height_mm`` are full spans in millimetres, so the board
    extends to half each dimension on either side of (0, 0). The edge bounds
    where the manufactured board ends, and ``cutouts`` are openings inside it.
    The renderer draws both on KiCad's edge-cuts layer. The outer edge is always
    a plain rectangle: notches and tabs cannot be expressed.
    """

    width_mm: float
    height_mm: float
    cutouts: tuple[Cutout, ...] = ()

    def __post_init__(self) -> None:
        """Require finite, positive spans so the boundary is meaningful.

        Zero or negative dimensions would make containment and page conversion
        ambiguous; non-finite values would poison those calculations.
        """
        if any(
            not isinstance(value, Real)
            or isinstance(cast(object, value), bool)
            or not math.isfinite(value)
            or value <= 0
            for value in (self.width_mm, self.height_mm)
        ):
            raise ValueError("board outline dimensions must be finite and positive")
        for index, cutout in enumerate(self.cutouts):
            if any(self.edge_margin(corner) <= 0 for corner in cutout.corners()):
                raise ValueError("board opening must leave material to the board edge")
            if any(not _are_apart(cutout, other) for other in self.cutouts[:index]):
                raise ValueError("board openings must not overlap or touch")

    def contains(
        self, placement: Placement, courtyard: Courtyard, overhang_mm: float = 0.0
    ) -> bool:
        """Check that a rotated keep-clear box has board under all of it.

        The placement is board-centred and the courtyard is the reserved
        rectangle around a part used to leave room for assembly. Rotation is in
        degrees counterclockwise. The rotated rectangle's axis-aligned extents
        are compared with the outline's half-width and half-height, which
        ``overhang_mm`` extends for a connector meant to reach past the outer
        edge. The box must also stay out of every opening. This does not detect
        overlap with another part or prove room for soldering and tools.
        """
        angle = math.radians(placement.rotation_degrees)
        cosine, sine = abs(math.cos(angle)), abs(math.sin(angle))
        half_x = (courtyard.width_mm * cosine + courtyard.height_mm * sine) / 2
        half_y = (courtyard.width_mm * sine + courtyard.height_mm * cosine) / 2
        reach = overhang_mm + _ROUNDING_MM
        if (
            abs(placement.x_mm) + half_x > self.width_mm / 2 + reach
            or abs(placement.y_mm) + half_y > self.height_mm / 2 + reach
        ):
            return False
        corners = _courtyard_corners(placement, courtyard)
        return not any(cutout.overlaps(corners) for cutout in self.cutouts)

    def copper_margin(self, point: Point) -> float:
        """Distance from a point to the nearest edge or opening; negative off the board."""
        return min(
            (
                self.edge_margin(point),
                *(cutout.distance(point) for cutout in self.cutouts),
            )
        )

    def track_margin(self, start: Point, end: Point) -> float:
        """Smallest ``copper_margin`` along a straight track centre line."""
        return min(
            self.edge_margin(start),
            self.edge_margin(end),
            *(cutout.segment_distance(start, end) for cutout in self.cutouts),
        )

    def edge_margin(self, point: Point) -> float:
        """Distance to the outer edge, negative outside it."""
        return min(
            self.width_mm / 2 - abs(point.x_mm), self.height_mm / 2 - abs(point.y_mm)
        )


def _are_apart(opening: Cutout, other: Cutout) -> bool:
    """Whether two openings leave board between their enclosing rectangles."""
    across = abs(opening.center.x_mm - other.center.x_mm)
    along = abs(opening.center.y_mm - other.center.y_mm)
    return (
        across - (opening.width_mm + other.width_mm) / 2 > _TOUCHING_MM
        or along - (opening.height_mm + other.height_mm) / 2 > _TOUCHING_MM
    )


def _courtyard_corners(placement: Placement, courtyard: Courtyard) -> tuple[Point, ...]:
    """The keep-clear box in board coordinates, seen from above.

    Rotation is counterclockwise from the mounting side, so a bottom part turns
    the other way when seen from above.
    """
    angle = math.radians(placement.rotation_degrees)
    if placement.side is Side.BOTTOM:
        angle = -angle
    cosine, sine = math.cos(angle), math.sin(angle)
    x, y = courtyard.width_mm / 2, courtyard.height_mm / 2
    return tuple(
        Point(
            placement.x_mm + dx * cosine - dy * sine,
            placement.y_mm + dx * sine + dy * cosine,
        )
        for dx, dy in ((-x, -y), (x, -y), (x, y), (-x, y))
    )
