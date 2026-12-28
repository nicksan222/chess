"""How the flat cable of the screen hangs, seen from the side as X and Z.

The bought cable is longer than the way it bridges, so it drops into a U between its two
stiff ends. Plain Python, so the path can be tested without Blender. It shows that the
slack has room; the real cable will curve a little differently.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise
from math import cos, hypot, pi, sin

from shared import dimensions as d
from shared.components.display_cable import DISPLAY_CABLE_LENGTH_MM
from shared.components.touchscreen import TOUCHSCREEN_CABLE_SLOT
from shared.dimensions.shapes import Point
from shared.electronics.references import ComponentReference

# Not in the contract, typical of 0.5 mm flat cables: 8 mm of stiffener at each end, of
# which 3.5 mm sits in the connector.
_INSERTED_MM = 3.5
_STIFFENER_MM = 8.0

_ARC_STEPS = 24


@dataclass(frozen=True, slots=True)
class CableEnds:
    """The two tips of a cable and the straight piece behind each."""

    start: Point
    end: Point
    straight_mm: float


def cable_path(ends: CableEnds, length_mm: float) -> tuple[Point, ...]:
    """A path from tip to tip: straight, down, round a U, up and straight again.

    Its four quarter bends share one radius, the widest that fits between the stiff ends.
    """
    x0, z0 = ends.start[0] + ends.straight_mm, ends.start[1]
    x1, z1 = ends.end[0] - ends.straight_mm, ends.end[1]
    radius = (x1 - x0) / 4.0
    if radius <= 0.0:
        raise ValueError("The stiff ends leave the cable no room to bend")
    # What the bends leave is split so that both ends meet their own height.
    straight_down_and_up = length_mm - 2.0 * ends.straight_mm - 2.0 * pi * radius
    down = (straight_down_and_up + z0 - z1) / 2.0
    up = straight_down_and_up - down
    if min(down, up) < 0.0:
        raise ValueError(f"A cable of {length_mm:g} mm is too short for its two ends")
    bottom = z0 - 2.0 * radius - down
    middle = (x0 + x1) / 2.0
    return (
        ends.start,
        *_bend((x0, z0 - radius), radius, (90.0, 0.0)),
        *_bend((middle, bottom + radius), radius, (180.0, 270.0)),
        *_bend((middle, bottom + radius), radius, (270.0, 360.0))[1:],
        *_bend((x1, z1 - radius), radius, (180.0, 90.0)),
        ends.end,
    )


def _bend(centre: Point, radius: float, angles: tuple[float, float]) -> list[Point]:
    start, end = angles
    turns = [
        (start + (end - start) * step / _ARC_STEPS) * pi / 180.0
        for step in range(_ARC_STEPS + 1)
    ]
    return [(centre[0] + radius * cos(a), centre[1] + radius * sin(a)) for a in turns]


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


def screen_cable_path() -> tuple[Point, ...]:
    """The path of the bought cable from the module's slot to the board's connector."""
    slot = d.screen_on_board_rect(TOUCHSCREEN_CABLE_SLOT)
    connector = d.STRIP_PLACEMENTS[ComponentReference.DISPLAY_CONNECTOR]
    if connector.part is None:
        raise ValueError("The display connector has no part to plug the cable into")
    height = connector.part.require_body_mm()[2]
    ends = CableEnds(
        start=(
            slot.x1 - _INSERTED_MM,
            sum(d.screen_on_board_z(TOUCHSCREEN_CABLE_SLOT)) / 2,
        ),
        end=(
            d.SCREEN_CABLE_RESERVE_MM.x1 + _INSERTED_MM,
            d.PCB_UNDERSIDE_Z_MM - height / 2.0,
        ),
        straight_mm=_STIFFENER_MM,
    )
    return cable_path(ends, DISPLAY_CABLE_LENGTH_MM)
