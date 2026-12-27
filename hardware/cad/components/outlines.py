"""Flat outlines, counterclockwise and in millimetres, for the solids of `solids.py`.

Plain Python, so the shapes can be tested without Blender.
"""

from math import cos, hypot, radians, sin

from shared.dimensions import Rect
from shared.dimensions.shapes import Point

# Fine enough that no chord leaves an arc of this board by more than 0.01 mm.
_ARC_STEP_DEGREES = 5


def _arc(centre: Point, radius: float, start: float, sweep: int) -> tuple[Point, ...]:
    """Points on an arc from the angle `start` through `sweep` degrees."""
    x, y = centre
    return tuple(
        (
            x + radius * cos(radians(start + step)),
            y + radius * sin(radians(start + step)),
        )
        for step in range(0, sweep + 1, _ARC_STEP_DEGREES)
    )


def circle(centre: Point, diameter: float) -> tuple[Point, ...]:
    """A round outline."""
    return _arc(centre, diameter / 2.0, 0.0, 360 - _ARC_STEP_DEGREES)


def hexagon(centre: Point, across_flats: float) -> tuple[Point, ...]:
    """A regular hexagon with two of its flats along X."""
    radius = across_flats / 2.0 / cos(radians(30))
    return tuple(
        (
            centre[0] + radius * cos(radians(60 * corner)),
            centre[1] + radius * sin(radians(60 * corner)),
        )
        for corner in range(6)
    )


def rounded_rectangle(rect: Rect, radius: float) -> tuple[Point, ...]:
    """A rectangle with its corners rounded by `radius`."""
    if not 0.0 < 2.0 * radius < min(rect.size_mm):
        raise ValueError(f"A corner radius of {radius:g} mm does not fit {rect}")
    inner = rect.grown(-radius)
    corners = (
        (inner.x1, inner.y1),
        (inner.x0, inner.y1),
        (inner.x0, inner.y0),
        (inner.x1, inner.y0),
    )
    return tuple(
        point
        for quarter, corner in enumerate(corners)
        for point in _arc(corner, radius, 90.0 * quarter, 90)
    )


def slot(
    centre: Point, size: tuple[float, float], direction: Point
) -> tuple[Point, ...]:
    """A slot of (width, length) with round ends, lying along `direction`."""
    width, length = size
    if length <= width:
        raise ValueError(f"A slot must be longer than wide, not {size}")
    reach = hypot(*direction)
    if reach == 0.0:
        raise ValueError("A slot needs a direction")
    along = (direction[0] / reach, direction[1] / reach)
    half_travel = (length - width) / 2.0
    # Drawn along +X around the origin, then turned and moved.
    upright = (
        *_arc((half_travel, 0.0), width / 2.0, -90.0, 180),
        *_arc((-half_travel, 0.0), width / 2.0, 90.0, 180),
    )
    return tuple(
        (
            centre[0] + x * along[0] - y * along[1],
            centre[1] + x * along[1] + y * along[0],
        )
        for x, y in upright
    )
