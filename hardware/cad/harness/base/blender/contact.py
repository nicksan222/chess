"""Whether two closed meshes meet, without computing what they share.

Role: the quick question behind the fit check and the assembly check. A mesh is read once
in board coordinates; moving it only shifts its corners.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cached_property

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from cad.harness.base.blender import modeling
from cad.harness.base.path import Offset

# Along no edge or face that a design uses, so a ray meets faces and not edges.
_RAY = Vector((0.1305, 0.2705, 0.9539)).normalized()
_PAST_MM = 1e-4


class Solid:
    """One closed mesh in board coordinates."""

    def __init__(
        self,
        name: str,
        corners: Sequence[Offset],
        faces: Sequence[tuple[int, ...]],
        shell_corners: Sequence[int],
    ) -> None:
        self.name = name
        self.corners = corners
        self.faces = faces
        # One corner of every separate surface; it stands for the whole surface.
        self._shell_corners = shell_corners
        self.low = tuple(min(corner[axis] for corner in corners) for axis in range(3))
        self.high = tuple(max(corner[axis] for corner in corners) for axis in range(3))

    @classmethod
    def of(cls, part: bpy.types.Object) -> Solid:
        mesh = modeling.require_object_data(part, bpy.types.Mesh)
        corners = [
            (part.matrix_world @ corner.co).to_tuple() for corner in mesh.vertices
        ]
        faces = [tuple(face.vertices) for face in mesh.polygons]
        return cls(part.name, corners, faces, _one_per_shell(len(corners), faces))

    def moved(self, by: Offset) -> Solid:
        dx, dy, dz = by
        return Solid(
            self.name,
            [(x + dx, y + dy, z + dz) for x, y, z in self.corners],
            self.faces,
            self._shell_corners,
        )

    def meets(self, other: Solid) -> bool:
        """Whether the two share space; faces that only lie on each other are undecided."""
        if any(
            low >= other_high or other_low >= high
            for low, high, other_low, other_high in zip(
                self.low, self.high, other.low, other.high, strict=True
            )
        ):
            return False
        return (
            bool(self._tree.overlap(other._tree))
            or self._holds_a_shell_of(other)
            or other._holds_a_shell_of(self)
        )

    @cached_property
    def _tree(self) -> BVHTree:
        tree = BVHTree.FromPolygons(
            self.corners, self.faces, all_triangles=False, epsilon=0.0
        )
        if tree is None:
            raise RuntimeError(f"{self.name}: no surface to search")
        return tree

    def _holds_a_shell_of(self, other: Solid) -> bool:
        return any(self._holds(other.corners[index]) for index in other._shell_corners)

    def _holds(self, point: Offset) -> bool:
        """Whether a point lies inside: a ray from it leaves once more than it enters."""
        if not all(
            low < value < high
            for value, low, high in zip(point, self.low, self.high, strict=True)
        ):
            return False
        origin, crossings = Vector(point), 0
        while True:
            hit, _, _, _ = self._tree.ray_cast(origin, _RAY)
            if hit is None:
                return crossings % 2 == 1
            crossings += 1
            origin = hit + _RAY * _PAST_MM


def _one_per_shell(count: int, faces: Sequence[tuple[int, ...]]) -> tuple[int, ...]:
    """The lowest corner number of every connected surface."""
    lowest = list(range(count))

    def root(corner: int) -> int:
        while lowest[corner] != corner:
            lowest[corner] = corner = lowest[lowest[corner]]
        return corner

    for first, *others in faces:
        for other in others:
            low, high = sorted((root(first), root(other)))
            lowest[high] = low
    return tuple(corner for corner in range(count) if lowest[corner] == corner)
