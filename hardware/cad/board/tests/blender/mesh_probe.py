"""Looks into one mesh in board coordinates, and makes damaged copies of it."""

from __future__ import annotations

from collections.abc import Generator, Iterable
from contextlib import contextmanager
from typing import cast

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from cad.components import solids
from cad.components.solids import Point3
from cad.harness.base.blender import modeling
from shared.dimensions import Rect
from shared.dimensions.shapes import Span

# Steps past a face that was just hit.
_PAST_MM = 1e-4


class MeshProbe:
    """Answers where a mesh is solid."""

    def __init__(self, part: bpy.types.Object) -> None:
        self.part = part
        mesh = modeling.require_object_data(part, bpy.types.Mesh)
        self.mesh = mesh
        self.corners = [
            cast(Vector, part.matrix_world @ vertex.co) for vertex in mesh.vertices
        ]
        # Rays start clear of the mesh.
        self._below = min(corner.z for corner in self.corners) - 1.0
        self._above = max(corner.z for corner in self.corners) + 1.0
        self._tree = BVHTree.FromPolygons(
            [corner.to_tuple() for corner in self.corners],
            [tuple(face.vertices) for face in mesh.polygons],
            all_triangles=False,
            epsilon=0.0,
        )

    def crossings(self, start: Point3, direction: Point3) -> list[float]:
        """Distances at which a ray meets a face, nearest first."""
        ray = Vector(direction).normalized()
        origin = Vector(start)
        found: list[float] = []
        travelled = 0.0
        while True:
            _, _, _, distance = self._tree.ray_cast(origin + ray * travelled, ray)
            if distance is None:
                return found
            travelled += cast(float, distance)
            found.append(travelled)
            travelled += _PAST_MM

    def section(self, x: float, y: float) -> tuple[Span, ...]:
        """Solid height ranges over one place, lowest first."""
        below = self._below
        heights = [
            below + distance for distance in self.crossings((x, y, below), (0, 0, 1))
        ]
        if len(heights) % 2:
            raise AssertionError(f"The mesh is open at ({x:g}, {y:g})")
        return tuple(zip(heights[::2], heights[1::2], strict=True))

    def seen_from_above(self, x: float, y: float) -> tuple[float, str]:
        """Height and material of the first face under a place."""
        _, _, index, distance = self._tree.ray_cast(
            Vector((x, y, self._above)), Vector((0, 0, -1))
        )
        if index is None or distance is None:
            raise AssertionError(f"Nothing lies under ({x:g}, {y:g})")
        slot = self.mesh.polygons[index].material_index
        return (self._above - cast(float, distance), self.mesh.materials[slot].name)


class MeshParts:
    """The corners, edges and faces of a part, open for reading and for damage."""

    def __init__(self, part: bpy.types.Object) -> None:
        self._mesh = modeling.require_object_data(part, bpy.types.Mesh)
        self.bm = bmesh.new()
        self.bm.from_mesh(self._mesh)
        self.corners = list(cast(Iterable[bmesh.types.BMVert], self.bm.verts))
        self.edges = list(cast(Iterable[bmesh.types.BMEdge], self.bm.edges))
        self.faces = list(cast(Iterable[bmesh.types.BMFace], self.bm.faces))

    def shells(self) -> int:
        """Bodies that share no corner."""
        waiting = set(self.corners)
        shells = 0
        while waiting:
            shells += 1
            reached = [waiting.pop()]
            while reached:
                corner = reached.pop()
                for edge in cast(Iterable[bmesh.types.BMEdge], corner.link_edges):
                    other = edge.other_vert(corner)
                    if other in waiting:
                        waiting.remove(other)
                        reached.append(other)
        return shells

    def save(self) -> None:
        """Write the changes into the part."""
        self.bm.to_mesh(self._mesh)
        self.bm.free()


@contextmanager
def altered(part: bpy.types.Object) -> Generator[bpy.types.Object]:
    """A copy of a part to damage; the part itself stays as it is."""
    copy = cast(bpy.types.Object, part.copy())
    copy.data = cast(
        bpy.types.Mesh, modeling.require_object_data(part, bpy.types.Mesh).copy()
    )
    copy.name = f"Damaged_{part.name}"
    bpy.context.scene.collection.objects.link(copy)
    bpy.context.view_layer.update()
    try:
        yield copy
    finally:
        mesh = modeling.require_object_data(copy, bpy.types.Mesh)
        bpy.data.objects.remove(copy, do_unlink=True)
        bpy.data.meshes.remove(mesh)


@contextmanager
def with_box(
    part: bpy.types.Object, operation: str, rect: Rect, z_mm: Span
) -> Generator[bpy.types.Object]:
    """A copy with one box added ("UNION") or cut away ("DIFFERENCE")."""
    with altered(part) as copy:
        tool = solids.box("Damage", rect, z_mm, bpy.context.scene.collection)
        modeling.boolean_apply(copy, tool, operation, solver="MANIFOLD")
        bpy.data.objects.remove(tool, do_unlink=True)
        yield copy
