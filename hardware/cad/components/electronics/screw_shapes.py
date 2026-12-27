"""Half sections of screws, washers and rings, as (radius, z).

The bearing face lies at z 0 and the head above it. Threads are drawn as plain cylinders.
"""

from shared.dimensions.shapes import Point

Section = tuple[Point, ...]

# Shape of the hole for the key and of the domed head; only pictures use them.
_KEY_RADIUS_PER_THREAD = 0.45
_KEY_DEPTH_PER_HEAD = 0.55


def socket_head(thread: float, length: float, head: Point) -> Section:
    """A cylinder-head screw; `head` is its diameter and height."""
    radius, height = head[0] / 2.0, head[1]
    return _screw(thread, length, height, ((radius, 0.0), (radius, height)))


def button_head(thread: float, length: float, head: Point) -> Section:
    """A low domed screw; `head` is its diameter and height."""
    radius, height = head[0] / 2.0, head[1]
    dome = tuple(
        (radius * across, height * up)
        for across, up in (
            (1.0, 0.0),
            (1.0, 0.25),
            (0.92, 0.6),
            (0.78, 0.85),
            (0.6, 1.0),
        )
    )
    return _screw(thread, length, height, dome)


def _screw(thread: float, length: float, height: float, head: Section) -> Section:
    key = thread * _KEY_RADIUS_PER_THREAD
    floor = height * (1.0 - _KEY_DEPTH_PER_HEAD)
    shank = thread / 2.0
    return (
        (0.0, -length),
        (shank, -length),
        (shank, 0.0),
        *head,
        (key, height),
        (key, floor),
        (0.0, floor),
    )


def ring(outer: float, inner: float, thickness: float) -> Section:
    """A washer, shim, insert or tube standing on z 0."""
    return (
        (inner / 2.0, 0.0),
        (outer / 2.0, 0.0),
        (outer / 2.0, thickness),
        (inner / 2.0, thickness),
    )


def from_below(section: Section) -> Section:
    """The same part driven in from the other side."""
    return tuple((radius, -z) for radius, z in section)
