"""Whether the seated parts share space that only one of them can have.

Role: the check of the finished assembly. Every pair of bodies is looked at; only pairs
that meet are cut with each other to measure how much they share. Bodies of one bought
product, and pairs with a declared joint, may overlap.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import cast

import bpy

from cad.harness.base.blender import validation
from cad.harness.base.blender.contact import Solid
from cad.harness.base.path import Offset

# Rounding of the mesh coordinates over the largest faces that lie on each other.
NOISE_MM3 = 0.01
# Faces in one plane neither meet nor miss. Shifting one body by less than any printer can
# show makes every real overlap visible.
_NUDGE_MM: Offset = (0.00011, 0.00013, 0.00017)


@dataclass(frozen=True, slots=True)
class Overlap:
    """Two bodies and the space both of them claim."""

    first: str
    second: str
    volume_mm3: float


@dataclass(frozen=True, slots=True)
class FitReport:
    """How many pairs were looked at, and those that share space."""

    pairs: int
    overlaps: tuple[Overlap, ...]

    @property
    def collisions(self) -> tuple[Overlap, ...]:
        return tuple(o for o in self.overlaps if o.volume_mm3 > NOISE_MM3)

    @property
    def largest_mm3(self) -> float:
        return max((overlap.volume_mm3 for overlap in self.overlaps), default=0.0)


def fit_bodies(objects: Iterable[bpy.types.Object]) -> list[bpy.types.Object]:
    """The meshes that take up space: no artwork and nothing pressed into its hole."""
    return [
        part for part in objects if part.type == "MESH" and part.get("fit_check", True)
    ]


def joined_on_purpose(first: bpy.types.Object, second: bpy.types.Object) -> bool:
    """Whether two bodies belong to one product or name each other as joined."""
    a, b = _product(first), _product(second)
    return a == b or a in _mates(second) or b in _mates(first)


def _product(part: bpy.types.Object) -> str:
    return cast(str, part["physical_reference"])


def _mates(part: bpy.types.Object) -> Sequence[str]:
    return cast(Sequence[str], part.get("fit_mates", ()))


def seated_fit(objects: Iterable[bpy.types.Object]) -> FitReport:
    """Compare every body with every other one."""
    solids = {part: Solid.of(part) for part in fit_bodies(objects)}
    pairs = [
        pair
        for pair in validation.aabb_overlap_pairs(solids)
        if not joined_on_purpose(*pair)
    ]
    return FitReport(
        len(pairs),
        tuple(
            Overlap(
                first.name,
                second.name,
                validation.overlap_volume_mm3(first, second),
            )
            for first, second in pairs
            if solids[first].moved(_NUDGE_MM).meets(solids[second])
        ),
    )
