"""The flat shapes that a fabrication file draws.

Every pad, track, hole and filled area of these files has the same form: a point, a line or
a polygon, thickened on all sides by a radius. So the gap between any two is exact.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import pairwise

type Place = tuple[float, float]  # X and Y in millimetres, seen from above, Y upwards.

# Finer than any machine works, and coarser than the rounding of all the files together.
SAME_PLACE_MM = 0.005


def words(place: Place) -> str:
    """A place as KiCad shows it, whose Y counts downwards."""
    return f"({place[0]:.3f}, {0 - place[1]:.3f}) mm"  # Never "-0.000".


@dataclass(frozen=True)
class Box:
    """The upright rectangle around a shape, in millimetres."""

    left: float
    lower: float
    right: float
    upper: float

    @property
    def size_mm(self) -> tuple[float, float]:
        return self.right - self.left, self.upper - self.lower

    def grown(self, by_mm: float) -> "Box":
        return Box(
            self.left - by_mm,
            self.lower - by_mm,
            self.right + by_mm,
            self.upper + by_mm,
        )

    def holds(self, other: "Box") -> bool:
        return self.margin(other) >= -SAME_PLACE_MM

    def margin(self, inner: "Box") -> float:
        """How far it reaches past the other one on the side where that is least."""
        return min(
            inner.left - self.left,
            inner.lower - self.lower,
            self.right - inner.right,
            self.upper - inner.upper,
        )


@dataclass(frozen=True)
class Shape:
    """Corners, thickened by ``radius_mm``.

    ``filled`` says that the corners go round an area. Otherwise they are a point or the
    bends of a line.
    """

    corners: tuple[Place, ...]
    radius_mm: float = 0.0
    filled: bool = False

    @classmethod
    def disc(cls, at: Place, diameter_mm: float) -> "Shape":
        return cls((at,), diameter_mm / 2)

    @classmethod
    def line(cls, bends: Sequence[Place], width_mm: float) -> "Shape":
        return cls(_without_repeats(bends), width_mm / 2)

    @classmethod
    def area(cls, corners: Sequence[Place], radius_mm: float = 0.0) -> "Shape":
        kept = _without_repeats(corners)
        return cls(kept[:-1] if kept[0] == kept[-1] else kept, radius_mm, filled=True)

    def moved(self, to: Place) -> "Shape":
        return replace(
            self, corners=tuple((x + to[0], y + to[1]) for x, y in self.corners)
        )

    def grown(self, by_mm: float) -> "Shape":
        return replace(self, radius_mm=self.radius_mm + by_mm)

    def sides(self) -> tuple[tuple[Place, Place], ...]:
        """A point has one side, without length."""
        if self.filled:
            return tuple(zip(self.corners, _next(self.corners), strict=True))
        return tuple(pairwise(self.corners)) or ((self.corners[0], self.corners[0]),)

    def box(self) -> Box:
        across, along = [x for x, _ in self.corners], [y for _, y in self.corners]
        return Box(min(across), min(along), max(across), max(along)).grown(
            self.radius_mm
        )

    def area_mm2(self) -> float:
        """What it covers. Exact unless a line crosses itself or bends."""
        length = sum(math.dist(start, end) for start, end in self.sides())
        ends = math.pi * self.radius_mm**2
        if self.filled:
            return abs(_signed_area(self.corners)) + length * self.radius_mm + ends
        return 2 * length * self.radius_mm + ends

    def thinned(self, by_mm: float) -> "Shape | None":
        """What is left when every edge moves inwards, as etching moves it."""
        if by_mm <= self.radius_mm:
            return replace(self, radius_mm=self.radius_mm - by_mm)
        if not self.filled:
            return None
        return Shape(_moved_inwards(self.corners, by_mm - self.radius_mm), filled=True)


def _next[Item](items: tuple[Item, ...]) -> tuple[Item, ...]:
    """The follower of every item. The first one follows the last."""
    return (*items[1:], items[0])


def _without_repeats(places: Sequence[Place]) -> tuple[Place, ...]:
    """A corner that repeats the one before it has no direction."""
    return (places[0], *(place for last, place in pairwise(places) if place != last))


def _signed_area(corners: tuple[Place, ...]) -> float:
    """Positive when the corners go round counterclockwise."""
    pairs = zip(corners, _next(corners), strict=True)
    return sum(x * next_y - next_x * y for (x, y), (next_x, next_y) in pairs) / 2


def _moved_inwards(corners: tuple[Place, ...], by_mm: float) -> tuple[Place, ...]:
    """Each new corner is where the two sides that meet there cross after their move."""
    if _signed_area(corners) < 0:
        corners = corners[::-1]
    inwards = tuple(
        ((start[1] - end[1]) / length, (end[0] - start[0]) / length)
        for start, end in zip(corners, _next(corners), strict=True)
        for length in (math.dist(start, end),)
    )
    moved: list[Place] = []
    for corner, (x, y), (last_x, last_y) in zip(
        corners, inwards, (inwards[-1], *inwards[:-1]), strict=True
    ):
        step = by_mm / (1 + x * last_x + y * last_y)
        moved.append((corner[0] + step * (x + last_x), corner[1] + step * (y + last_y)))
    return tuple(moved)
