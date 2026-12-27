"""What a part would hit on its way to its seat.

Role: a drawing can show parts that fit and still cannot be put together. This moves the
real meshes along a straight or bent way in small steps and names every pair that meets.
Bodies are rigid and never tilt.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from itertools import product

import bpy

from cad.harness.base.blender.contact import Solid
from cad.harness.base.blender.fit import fit_bodies, joined_on_purpose
from cad.harness.base.path import Offset, stops


@dataclass(frozen=True, slots=True)
class Contact:
    """The first place on the way, as an offset from the seat, where two parts meet."""

    moving: str
    fixed: str
    offset_mm: Offset


def contacts(
    moving: Iterable[bpy.types.Object],
    fixed: Iterable[bpy.types.Object],
    way: Sequence[Offset],
) -> tuple[Contact, ...]:
    """Every pair that meets while the moving parts follow the way together.

    Pairs with a declared joint are left out: a plug has to enter its socket.
    """
    places = stops(way)
    movers = [(part, Solid.of(part)) for part in fit_bodies(moving)]
    standing = [(part, Solid.of(part)) for part in fit_bodies(fixed)]
    return tuple(
        Contact(mover.name, stander.name, place)
        for (moved_part, mover), (fixed_part, stander) in product(movers, standing)
        if not joined_on_purpose(moved_part, fixed_part)
        and (place := _first_meeting(mover, stander, places)) is not None
    )


def _first_meeting(
    mover: Solid, stander: Solid, places: Sequence[Offset]
) -> Offset | None:
    # Moving one part forwards or the other backwards is the same; the smaller is quicker.
    forwards = len(mover.corners) <= len(stander.corners)
    for place in _near(mover, stander, places):
        x, y, z = place
        if (
            mover.moved(place).meets(stander)
            if forwards
            else stander.moved((-x, -y, -z)).meets(mover)
        ):
            return place
    return None


def _near(mover: Solid, stander: Solid, places: Sequence[Offset]) -> Iterator[Offset]:
    """The places where the outer sizes overlap; most pairs have none."""
    # Between these offsets the outer size of the moving part covers the standing one.
    room = [
        (stands_low - high, stands_high - low)
        for low, high, stands_low, stands_high in zip(
            mover.low, mover.high, stander.low, stander.high, strict=True
        )
    ]
    if any(
        max(along) <= start or min(along) >= end
        for along, (start, end) in zip(zip(*places, strict=True), room, strict=True)
    ):
        return
    for place in places:
        if all(
            start < along < end for along, (start, end) in zip(place, room, strict=True)
        ):
            yield place
