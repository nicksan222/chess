"""The way of a part to its seat, as the places it passes.

Places are offsets from the seat, so (0, 0, 0) is where the part ends up. Plain Python:
`blender/motion.py` puts the meshes there.
"""

from collections.abc import Iterator, Sequence
from itertools import pairwise
from math import ceil, dist

Offset = tuple[float, float, float]

SEAT: Offset = (0.0, 0.0, 0.0)
# Shorter than the thinnest two parts together, so no part can jump over another.
STEP_MM = 0.5
# Seated parts touch each other on purpose, so the way ends just before the seat.
SHORT_OF_SEAT_MM = 0.02


def stops(way: Sequence[Offset], step_mm: float = STEP_MM) -> tuple[Offset, ...]:
    """Places on straight lines through the points of a way, then on to the seat."""
    if not way or way[-1] == SEAT:
        raise ValueError("A way starts away from the seat and does not name the seat")
    last = way[-1]
    left = SHORT_OF_SEAT_MM / dist(last, SEAT)
    corners = (*way, _between(last, SEAT, 1.0 - left))
    return (
        way[0],
        *(
            place
            for start, end in pairwise(corners)
            for place in _line(start, end, step_mm)
        ),
    )


def _line(start: Offset, end: Offset, step_mm: float) -> Iterator[Offset]:
    """The places after the start, up to the end."""
    count = ceil(dist(start, end) / step_mm)
    return (_between(start, end, index / count) for index in range(1, count + 1))


def _between(start: Offset, end: Offset, share: float) -> Offset:
    x, y, z = (a + (b - a) * share for a, b in zip(start, end, strict=True))
    return (x, y, z)
