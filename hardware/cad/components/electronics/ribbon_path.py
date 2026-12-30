"""How the wires of the screen's ribbon fold, seen from the side as X and Z.

The bought ribbon is longer than the way it bridges. Its slack lies in three layers under
the screen: out of the plug at the screen and to the right, back to the left, and to the
right again into the plug at the board. Plain Python, so the path can be tested without
Blender. It shows that the slack has room; the real wires will lie a little differently.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import cos, hypot, pi, sin

from shared import dimensions as d
from shared.components.display_ribbon import (
    DISPLAY_RIBBON_LENGTH_MM,
    DISPLAY_RIBBON_WIRE_DIAMETER_MM,
)
from shared.dimensions.layout_bodies import CONTRACT, ribbon_plugs
from shared.dimensions.shapes import Point

_ARC_STEP_DEGREES = 5


@dataclass(frozen=True, slots=True)
class RibbonEnds:
    """Where the middle of the wires leaves each plug, and how low it may hang."""

    # Downwards out of the plug at the screen.
    start: Point
    # To the right into the plug at the board.
    end: Point
    lowest_z: float


def ribbon_path(ends: RibbonEnds, length_mm: float) -> tuple[Point, ...]:
    """A path of a length from plug to plug: down, right, left and right again.

    Both turns have the same radius, so the three layers share the height evenly. They lie
    in the middle between the plugs, and their distance takes up the slack.
    """
    (x0, z0), (x1, z1) = ends.start, ends.end
    low = ends.lowest_z
    corner, turn = z0 - low, (z1 - low) / 4.0
    if min(corner, turn) <= 0.0:
        raise ValueError("The plugs leave the wires no room to bend")
    straight = length_mm - pi / 2.0 * corner - 2.0 * pi * turn
    overlap = (straight - (x1 - x0 - corner)) / 2.0
    if overlap < 0.0:
        raise ValueError(f"A ribbon of {length_mm:g} mm is too short to fold")
    middle = (x0 + corner + x1) / 2.0
    left, right = middle - overlap / 2.0, middle + overlap / 2.0
    if right + turn > x1:
        raise ValueError(f"A ribbon of {length_mm:g} mm is too long for its space")
    return (
        *_bend((x0 + corner, z0), corner, (180, 270)),
        *_bend((right, low + turn), turn, (-90, 90)),
        *_bend((left, z1 - turn), turn, (270, 90)),
        ends.end,
    )


def _bend(centre: Point, radius: float, angles: tuple[int, int]) -> tuple[Point, ...]:
    start, end = angles
    step = _ARC_STEP_DEGREES if end > start else -_ARC_STEP_DEGREES
    turns = (degrees * pi / 180.0 for degrees in range(start, end + step, step))
    return tuple(
        (centre[0] + radius * cos(a), centre[1] + radius * sin(a)) for a in turns
    )


def strip_outline(path: Sequence[Point], thickness: float) -> tuple[Point, ...]:
    """The closed outline of a strip of a thickness that follows a path."""
    half = thickness / 2.0
    first, last = path[0], path[-1]
    before = (2.0 * first[0] - path[1][0], 2.0 * first[1] - path[1][1])
    after = (2.0 * last[0] - path[-2][0], 2.0 * last[1] - path[-2][1])
    left: list[Point] = []
    right: list[Point] = []
    padded = (before, *path, after)
    for (a, b), (_, c) in pairwise(pairwise(padded)):
        dx, dz = c[0] - a[0], c[1] - a[1]
        reach = hypot(dx, dz)
        across = (-dz / reach * half, dx / reach * half)
        left.append((b[0] + across[0], b[1] + across[1]))
        right.append((b[0] - across[0], b[1] - across[1]))
    return (*right, *reversed(left))


def screen_ribbon_path() -> tuple[Point, ...]:
    """The path of the bought ribbon, drawn as if all of its length were wire."""
    at_screen, at_board = ribbon_plugs(CONTRACT)
    ends = RibbonEnds(
        start=(at_screen.outline.centre_mm[0], at_screen.z_mm[0]),
        end=(at_board.outline.x0, sum(at_board.z_mm) / 2.0),
        lowest_z=d.SCREEN_CABLE_RESERVE_Z_MM[0] + DISPLAY_RIBBON_WIRE_DIAMETER_MM / 2.0,
    )
    return ribbon_path(ends, DISPLAY_RIBBON_LENGTH_MM)
