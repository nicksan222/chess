"""Straight lines through a printed part, and the material each one must cross.

Role: the vocabulary of the native part tests. A `Section` says where a line runs and which
stretches of it are solid. Lines just inside and just outside every edge of a shape fix its
size and its place at once. There is no Blender here: `part_probe.py` measures the mesh.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from enum import IntEnum
from math import cos, inf, pi, sin

from shared.dimensions import Rect, Shape
from shared.dimensions.shapes import Point, Span

# How far a line stays from the edge it looks at, so also the error it lets pass.
EDGE_MM = 0.05
_CIRCLE_POINTS = 8


class Axis(IntEnum):
    """The direction a line runs in."""

    X = 0
    Y = 1
    Z = 2


@dataclass(frozen=True, slots=True)
class Section:
    """One line, the feature it belongs to and the solid stretches along it."""

    feature: str
    axis: Axis
    # The two other coordinates of the line, in X, Y, Z order.
    at: Point
    solid: tuple[Span, ...]
    # Only this stretch of the line counts.
    within: Span = (-inf, inf)


def lines(
    feature: str,
    axis: Axis,
    points: Iterable[Point],
    solid: tuple[Span, ...],
    within: Span = (-inf, inf),
) -> Iterator[Section]:
    """The same expectation at several places."""
    return (Section(feature, axis, point, solid, within) for point in points)


def inner_points(shape: Shape) -> tuple[Point, ...]:
    """The middle, and points just inside every edge and corner."""
    if isinstance(shape, Rect):
        inner = shape.grown(-EDGE_MM)
        corners = tuple(
            (x, y) for x in (inner.x0, inner.x1) for y in (inner.y0, inner.y1)
        )
        return (shape.centre_mm, *_edge_middles(inner), *corners)
    return ((shape.x, shape.y), *_around((shape.x, shape.y), shape.radius - EDGE_MM))


def outer_points(shape: Shape) -> tuple[Point, ...]:
    """Points just outside every edge; of a rectangle left, right, low and high."""
    if isinstance(shape, Rect):
        return _edge_middles(shape.grown(EDGE_MM))
    return _around((shape.x, shape.y), shape.radius + EDGE_MM)


def _edge_middles(rect: Rect) -> tuple[Point, ...]:
    x, y = rect.centre_mm
    return ((rect.x0, y), (rect.x1, y), (x, rect.y0), (x, rect.y1))


def _around(centre: Point, radius: float) -> tuple[Point, ...]:
    turns = (2.0 * pi * index / _CIRCLE_POINTS for index in range(_CIRCLE_POINTS))
    return tuple(
        (centre[0] + radius * cos(turn), centre[1] + radius * sin(turn))
        for turn in turns
    )
