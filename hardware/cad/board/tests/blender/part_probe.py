"""Measure a printed part as a solid: what a line crosses and what a body would hit.

Role: the only Blender code the part tests need. A probe reads one mesh once. `with_hole`
and `with_lump` give a probe of a damaged copy, so each test can prove that it notices a
broken part. Import it inside a test: it needs Blender's own Python.
"""

from __future__ import annotations

from collections.abc import Callable, Generator, Iterable
from contextlib import contextmanager
from typing import cast

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from cad.board.tests.blender.sections import Axis, Section
from cad.harness.base.blender import modeling
from cad.harness.base.blender.modeling import Prism
from cad.harness.base.component import PrintableComponent
from shared.dimensions.shapes import Point, Span, outline

# Rounding of a mesh coordinate, far below anything a printer can show.
_TOLERANCE_MM = 0.01
# Farther out than any printed part.
_OUTSIDE_MM = 1_000.0
# A ray goes on this far behind the surface it has just met.
_STEP_MM = 0.0005


def printed_part(component: PrintableComponent) -> bpy.types.Object:
    """The seated part of the open assembly, or a new one when a test runs on its own."""
    seated = bpy.data.objects.get(component.reference)
    if seated is not None:
        return seated
    collection = modeling.new_collection(f"Native_Test_{component.reference}")
    (part,) = component.build(collection, collection, {})
    return part


class PartProbe:
    """One printed part, measured in assembly coordinates."""

    def __init__(self, part: bpy.types.Object) -> None:
        self.part = part
        mesh = bmesh.new()
        mesh.from_mesh(modeling.require_object_data(part, bpy.types.Mesh))
        mesh.transform(part.matrix_world)
        self._surface = BVHTree.FromBMesh(mesh, epsilon=0.0)
        # Euler's formula for one closed shell: V - E + F = 2 - 2 x (ways through it).
        self.ways_through = (
            1 - (len(mesh.verts) - len(mesh.edges) + len(mesh.faces)) // 2
        )
        mesh.free()

    @property
    def colours(self) -> set[str]:
        """The materials that the faces show; a face in an empty slot shows ""."""
        mesh = modeling.require_object_data(self.part, bpy.types.Mesh)
        slots = cast(Iterable[bpy.types.Material | None], mesh.materials)
        names = [slot.name if slot is not None else "" for slot in slots]
        return {
            names[face.material_index] if names else ""
            for face in cast(Iterable[bpy.types.MeshPolygon], mesh.polygons)
        }

    def solid_along(self, axis: Axis, at: Point) -> tuple[Span, ...]:
        """Every solid stretch of a line, as (enter, leave)."""
        origin = [*at[:axis], -_OUTSIDE_MM, *at[axis:]]
        direction = Vector([float(index == axis) for index in range(3)])
        crossings: list[float] = []
        while True:
            hit, normal, _, _ = self._surface.ray_cast(Vector(origin), direction)
            if hit is None or normal is None:
                break
            entering = normal[axis] < 0.0
            if entering != (len(crossings) % 2 == 0):
                raise RuntimeError(
                    f"{self.part.name}: the surface faces the wrong way at {tuple(hit)}"
                )
            crossings.append(hit[axis])
            origin[axis] = hit[axis] + _STEP_MM
        if len(crossings) % 2:
            raise RuntimeError(f"{self.part.name}: a line enters at {at} and stays in")
        return tuple(zip(crossings[::2], crossings[1::2], strict=True))

    def faults(self, sections: Iterable[Section]) -> dict[str, str]:
        """Each feature that differs from its sections, with its first difference."""
        faults: dict[str, str] = {}
        for section in sections:
            crossed = _clipped(
                self.solid_along(section.axis, section.at), section.within
            )
            if not _same(crossed, _clipped(section.solid, section.within)):
                faults.setdefault(
                    section.feature,
                    f"along {section.axis.name} at {section.at}: "
                    f"{crossed} instead of {section.solid}",
                )
        return faults

    def touches(self, body: Prism) -> bool:
        """Whether a body at its place would meet this part, if only at its surface.

        The part must be one solid: a loose piece inside the body would go unseen.
        """
        obj = modeling.upright_solid("Probe_Body", body, _scene_collection())
        solid = bmesh.new()
        solid.from_mesh(modeling.require_object_data(obj, bpy.types.Mesh))
        crossing = bool(self._surface.overlap(BVHTree.FromBMesh(solid, epsilon=0.0)))
        solid.free()
        _discard(obj)
        # A body whose surface crosses nothing lies wholly outside the part or inside it.
        height = sum(body.z_mm) / 2.0
        buried = any(
            bottom < height < top
            for bottom, top in self.solid_along(
                Axis.Z, outline(body.footprint).centre_mm
            )
        )
        return crossing or buried

    @contextmanager
    def with_hole(self, *holes: Prism) -> Generator[PartProbe]:
        """A copy of the part with material missing."""
        with self._altered(modeling.cut_prisms, holes) as probe:
            yield probe

    @contextmanager
    def with_lump(self, *lumps: Prism) -> Generator[PartProbe]:
        """A copy of the part with material too much."""
        with self._altered(modeling.add_prisms, lumps) as probe:
            yield probe

    @contextmanager
    def _altered(
        self,
        alter: Callable[
            [bpy.types.Object, Iterable[Prism], str, bpy.types.Collection], None
        ],
        prisms: Iterable[Prism],
    ) -> Generator[PartProbe]:
        copy = cast(bpy.types.Object, self.part.copy())
        copy.data = modeling.require_object_data(self.part, bpy.types.Mesh).copy()
        _scene_collection().objects.link(copy)
        try:
            alter(copy, prisms, "Damage", _scene_collection())
            yield PartProbe(copy)
        finally:
            _discard(copy)


def _scene_collection() -> bpy.types.Collection:
    return bpy.context.scene.collection


def _discard(obj: bpy.types.Object) -> None:
    mesh = modeling.require_object_data(obj, bpy.types.Mesh)
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh)


def _clipped(spans: Iterable[Span], within: Span) -> tuple[Span, ...]:
    """The stretches inside a window; one that only rounding lets in does not count."""
    low, high = within
    return tuple(
        (max(start, low), min(end, high))
        for start, end in spans
        if start < high - _TOLERANCE_MM and end > low + _TOLERANCE_MM
    )


def _same(crossed: tuple[Span, ...], expected: tuple[Span, ...]) -> bool:
    return len(crossed) == len(expected) and all(
        abs(measured - wanted) <= _TOLERANCE_MM
        for pair in zip(crossed, expected, strict=True)
        for measured, wanted in zip(*pair, strict=True)
    )
