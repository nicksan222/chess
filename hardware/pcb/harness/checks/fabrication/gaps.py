"""How far apart flat shapes are.

A plane has some ten thousand sides, too many to measure every pair. Two sides can only be
near each other when they overlap in height, once one of them is widened by the reach, and
sorted heights give those pairs at once.
"""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import cast

import numpy as np
import numpy.typing as npt

from .shapes import Shape

# The gap in millimetres of every two shapes within reach, by their numbers. Zero or less
# means that they touch. How far they overlap is not measured.
type Gaps = dict[tuple[int, int], float]
# The drill files count in thousandths of a millimetre, so a gap can be off by one.
_ROUNDING_MM = 0.001
type Array = npt.NDArray[np.float64]
type Indices = npt.NDArray[np.intp]
type _Flags = npt.NDArray[np.bool_]
type _Points = tuple[Array, Array]
type _Pairs = tuple[Indices, Indices]


def is_below(gap_mm: float, least_mm: float) -> bool:
    """Whether a gap is smaller than allowed by more than the rounding of the files."""
    return gap_mm < least_mm - _ROUNDING_MM


def gaps_between(
    ones: Sequence[Shape], others: Sequence[Shape], reach_mm: float
) -> Gaps:
    """Measure each shape of one list against each of the other."""
    if not ones or not others:
        return {}
    one, other = _Sides.of(ones), _Sides.of(others)
    found = _measured(one, other, _near(one, other, reach_mm), reach_mm)
    inside = {(shape, area) for area, shape in _holding(other, ones)}
    return found | dict.fromkeys(inside | _holding(one, others), 0.0)


def gaps_among(shapes: Sequence[Shape], reach_mm: float) -> Gaps:
    """Measure every two shapes of one list. The lower number comes first."""
    if not shapes:
        return {}
    sides = _Sides.of(shapes)
    first, second = _near(sides, sides, reach_mm)
    once = sides.owner[first] < sides.owner[second]
    found = _measured(sides, sides, (first[once], second[once]), reach_mm)
    inside = {
        (min(pair), max(pair)) for pair in _holding(sides, shapes) if pair[0] != pair[1]
    }
    return found | dict.fromkeys(inside, 0.0)


@dataclass(frozen=True, eq=False)
class _Sides:
    """All sides of some shapes in one table."""

    x: Array
    y: Array
    end_x: Array
    end_y: Array
    radius_mm: Array
    owner: Indices  # The number of the shape.
    filled: _Flags

    @classmethod
    def of(cls, shapes: Sequence[Shape]) -> "_Sides":
        by_shape = [shape.sides() for shape in shapes]
        sides = [side for sides in by_shape for side in sides]
        counts = [len(sides) for sides in by_shape]
        return cls(
            np.array([start[0] for start, _ in sides]),
            np.array([start[1] for start, _ in sides]),
            np.array([end[0] for _, end in sides]),
            np.array([end[1] for _, end in sides]),
            np.repeat([shape.radius_mm for shape in shapes], counts),
            np.repeat(np.arange(len(shapes)), counts),
            np.repeat([shape.filled for shape in shapes], counts),
        )

    def __getitem__(self, chosen: Indices) -> "_Sides":
        return _Sides(
            self.x[chosen],
            self.y[chosen],
            self.end_x[chosen],
            self.end_y[chosen],
            self.radius_mm[chosen],
            self.owner[chosen],
            self.filled[chosen],
        )

    def across(self) -> _Points:
        """From where to where each side reaches in width, with its thickness."""
        return self._span(self.x, self.end_x)

    def along(self) -> _Points:
        """The same in height."""
        return self._span(self.y, self.end_y)

    def _span(self, start: Array, end: Array) -> _Points:
        return (
            np.minimum(start, end) - self.radius_mm,
            np.maximum(start, end) + self.radius_mm,
        )


def _near(one: _Sides, other: _Sides, reach_mm: float) -> _Pairs:
    """The pairs of sides whose upright rectangles are no further apart than the reach."""
    (low, high), (other_low, other_high) = one.along(), other.along()
    # Of two spans that overlap, the one that starts later starts within the other.
    first, second = _starting_within(low, high + reach_mm, other_low)
    later, earlier = _starting_within(other_low, other_high + reach_mm, low)
    # An equal start is in the first list too.
    apart = np.flatnonzero(np.not_equal(other_low[later], low[earlier]))
    first = np.concatenate((first, earlier[apart]))
    second = np.concatenate((second, later[apart]))
    (left, right), (other_left, other_right) = one.across(), other.across()
    beside = np.flatnonzero(
        (left[first] <= other_right[second] + reach_mm)
        & (other_left[second] <= right[first] + reach_mm)
    )
    return first[beside], second[beside]


def _starting_within(low: Array, high: Array, starts: Array) -> _Pairs:
    """Every pair of a span and a start that lies in it."""
    order = np.argsort(starts)
    begin = np.searchsorted(starts[order], low, side="left")
    counts = np.searchsorted(starts[order], high, side="right") - begin
    span = np.repeat(np.arange(len(low)), counts)
    before = np.cumsum(counts) - counts
    return span, order[np.arange(len(span)) - before[span] + begin[span]]


def _measured(one: _Sides, other: _Sides, pairs: _Pairs, reach_mm: float) -> Gaps:
    """The smallest gap between the sides of each two shapes."""
    first, second = one[pairs[0]], other[pairs[1]]
    gap = _distance(first, second) - first.radius_mm - second.radius_mm
    near = np.flatnonzero(gap <= reach_mm)
    shapes = cast(list[int], first.owner[near].tolist())
    neighbours = cast(list[int], second.owner[near].tolist())
    values = cast(list[float], gap[near].tolist())
    found: Gaps = {}
    for shape, neighbour, value in zip(shapes, neighbours, values, strict=True):
        pair = shape, neighbour
        found[pair] = min(value, found.get(pair, value))
    return found


def _distance(one: _Sides, other: _Sides) -> Array:
    """From the middle line of each side to that of its partner; zero where they cross."""
    nearest = np.minimum(
        np.minimum(
            _from_point(one.x, one.y, other),
            _from_point(one.end_x, one.end_y, other),
        ),
        np.minimum(
            _from_point(other.x, other.y, one),
            _from_point(other.end_x, other.end_y, one),
        ),
    )
    crossing = _separates(one, other) & _separates(other, one)
    return np.where(crossing, 0.0, nearest)


def _from_point(x: Array, y: Array, side: _Sides) -> Array:
    run, rise = side.end_x - side.x, side.end_y - side.y
    squared = run**2 + rise**2
    way = ((x - side.x) * run + (y - side.y) * rise) / np.where(squared > 0, squared, 1)
    way = np.clip(way, 0, 1)
    return np.hypot(x - side.x - way * run, y - side.y - way * rise)


def _separates(line: _Sides, side: _Sides) -> _Flags:
    """Whether the two ends of the side lie left and right of the line."""
    run, rise = line.end_x - line.x, line.end_y - line.y
    start = run * (side.y - line.y) - rise * (side.x - line.x)
    end = run * (side.end_y - line.y) - rise * (side.end_x - line.x)
    return start * end < 0


def _holding(sides: _Sides, shapes: Sequence[Shape]) -> set[tuple[int, int]]:
    """Each area among the sides, with every shape whose first corner lies in it.

    A line from there to the far right crosses the edge an odd number of times. Where the
    area is cut open to leave out a hole, the line crosses both edges of the cut or none.
    """
    edges = sides[np.flatnonzero(sides.filled)]
    x: Array = np.array([shape.corners[0][0] for shape in shapes])
    y: Array = np.array([shape.corners[0][1] for shape in shapes])
    low, high = np.minimum(edges.y, edges.end_y), np.maximum(edges.y, edges.end_y)
    edge, shape = _starting_within(low, high, y)
    level = np.flatnonzero(
        np.logical_xor(edges.y[edge] > y[shape], edges.end_y[edge] > y[shape])
    )
    crossed, shape = edges[edge[level]], shape[level]
    way = (y[shape] - crossed.y) / (crossed.end_y - crossed.y)
    beyond = np.flatnonzero(crossed.x + way * (crossed.end_x - crossed.x) > x[shape])
    areas = cast(list[int], crossed.owner[beyond].tolist())
    held = cast(list[int], shape[beyond].tolist())
    crossings = Counter(zip(areas, held, strict=True))
    return {pair for pair, times in crossings.items() if times % 2 == 1}
