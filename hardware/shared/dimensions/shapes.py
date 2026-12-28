"""Rectangles and circles seen from above, and the distances between them.

Role: the vocabulary of every clearance check. Board outlines, openings, parts and screws
are all one of these two shapes, so one `gap` answers "how far apart" for any pair.
Coordinates are board millimetres; heights are kept separately, by whoever stacks shapes.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import hypot

# (x, y) in millimetres.
Point = tuple[float, float]
# (low, high) along one axis, in millimetres.
Span = tuple[float, float]

# Parts and boards are only ever turned by multiples of 90 degrees, so rotation is exact:
# cosine and sine of each quarter turn instead of floating-point trigonometry.
_QUARTER_TURNS = {0: (1.0, 0.0), 90: (0.0, 1.0), 180: (-1.0, 0.0), 270: (0.0, -1.0)}


def turned(vector: Point, degrees: float) -> Point:
    """A vector turned counterclockwise by a multiple of 90 degrees."""
    if degrees % 90.0:
        raise ValueError(f"{degrees:g} degrees is not a quarter turn")
    cos, sin = _QUARTER_TURNS[int(degrees) % 360]
    return (vector[0] * cos - vector[1] * sin, vector[0] * sin + vector[1] * cos)


@dataclass(frozen=True, slots=True)
class Rect:
    """A rectangle along the board axes, by its edges."""

    x0: float
    x1: float
    y0: float
    y1: float

    def __post_init__(self) -> None:
        if self.x0 >= self.x1 or self.y0 >= self.y1:
            raise ValueError(f"{self} must cover an area, low edge first")

    @classmethod
    def centred(cls, centre: Point, size: tuple[float, float]) -> Rect:
        """The rectangle of a size around a centre."""
        x, y = centre
        half_x, half_y = size[0] / 2.0, size[1] / 2.0
        return cls(x - half_x, x + half_x, y - half_y, y + half_y)

    @property
    def size_mm(self) -> tuple[float, float]:
        return (self.x1 - self.x0, self.y1 - self.y0)

    @property
    def centre_mm(self) -> Point:
        return ((self.x0 + self.x1) / 2.0, (self.y0 + self.y1) / 2.0)

    def grown(self, margin: float) -> Rect:
        """The same rectangle with every edge moved outwards (inwards if negative)."""
        return Rect(
            self.x0 - margin, self.x1 + margin, self.y0 - margin, self.y1 + margin
        )


@dataclass(frozen=True, slots=True)
class Circle:
    """A round hole, post, screw head or can."""

    x: float
    y: float
    radius: float

    def __post_init__(self) -> None:
        if self.radius <= 0.0:
            raise ValueError(f"{self} must have a positive radius")


Shape = Rect | Circle


def outline(shape: Shape) -> Rect:
    """The smallest rectangle around a shape."""
    if isinstance(shape, Rect):
        return shape
    return Rect.centred((shape.x, shape.y), (2.0 * shape.radius, 2.0 * shape.radius))


def gap(a: Shape, b: Shape) -> float:
    """The distance between two shapes; negative when they overlap."""
    if isinstance(a, Rect):
        return _rect_gap(a, b) if isinstance(b, Rect) else _circle_gap(b, a)
    if isinstance(b, Rect):
        return _circle_gap(a, b)
    return hypot(a.x - b.x, a.y - b.y) - a.radius - b.radius


def margin_inside(shape: Shape, outer: Rect) -> float:
    """The smallest distance from a shape to the edge around it; negative if it sticks out."""
    inner = outline(shape)
    return min(
        inner.x0 - outer.x0,
        outer.x1 - inner.x1,
        inner.y0 - outer.y0,
        outer.y1 - inner.y1,
    )


def _rect_gap(a: Rect, b: Rect) -> float:
    return _corner_distance(
        max(a.x0 - b.x1, b.x0 - a.x1), max(a.y0 - b.y1, b.y0 - a.y1)
    )


def _circle_gap(circle: Circle, rect: Rect) -> float:
    return (
        _corner_distance(
            max(rect.x0 - circle.x, circle.x - rect.x1),
            max(rect.y0 - circle.y, circle.y - rect.y1),
        )
        - circle.radius
    )


def _corner_distance(dx: float, dy: float) -> float:
    """The distance from the separations along both axes, negative inside both."""
    return hypot(dx, dy) if dx > 0.0 and dy > 0.0 else max(dx, dy)
