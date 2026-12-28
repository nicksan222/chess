"""Closed solids from measured outlines: boxes, prisms, turned parts and copies of them.

The origin of each is the middle of its extent, so an object's location says where the part
is. `cad.harness.base.blender.modeling` runs the booleans on them.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from itertools import pairwise
from math import cos, pi, sin
from typing import TYPE_CHECKING, Literal, cast

from shared.dimensions import Rect
from shared.dimensions.shapes import Point, Span

if TYPE_CHECKING:
    import bpy

Point3 = tuple[float, float, float]
Axis = Literal["x", "y", "z"]

# Turned parts are screws, washers and posts of a few millimetres.
_TURNED_SIDES = 48


def box(
    name: str, rect: Rect, z_mm: Span, collection: bpy.types.Collection
) -> bpy.types.Object:
    """A sharp-edged box over a board rectangle."""
    import bpy

    from cad.harness.base.blender import modeling

    low, high = z_mm
    bpy.ops.mesh.primitive_cube_add(location=(*rect.centre_mm, (low + high) / 2.0))
    part = modeling.active_object(f"creating box {name}")
    part.name = name
    part.dimensions = (*rect.size_mm, high - low)
    # Bake the scale into the mesh, so booleans see the real size.
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    modeling.move_to_collection(part, collection)
    return part


def prism(
    name: str,
    outline: Sequence[Point],
    span: Span,
    collection: bpy.types.Collection,
    axis: Axis = "z",
) -> bpy.types.Object:
    """An outline pulled along one axis; its coordinates lie on the other two, in order."""

    def placed(point: Point, along: float) -> Point3:
        u, v = point
        return {"x": (along, u, v), "y": (u, along, v), "z": (u, v, along)}[axis]

    count = len(outline)
    corners = [placed(point, along) for along in span for point in outline]
    sides = [
        (i, (i + 1) % count, (i + 1) % count + count, i + count) for i in range(count)
    ]
    ends = [tuple(range(count)), tuple(range(count, 2 * count))]
    return _solid(name, corners, [*ends, *sides], collection)


def turned(
    name: str,
    profile: Sequence[Point],
    collection: bpy.types.Collection,
) -> bpy.types.Object:
    """A round part from its (radius, z) half section.

    A section that starts and ends on the axis makes a solid part; one that stays clear of
    the axis is closed by its last edge and makes a ring.
    """
    corners: list[Point3] = []
    rows: list[tuple[int, ...]] = []
    for radius, z in profile:
        sides = _TURNED_SIDES if radius > 0.0 else 1
        first = len(corners)
        angles = [2.0 * pi * side / sides for side in range(sides)]
        corners += [(radius * cos(a), radius * sin(a), z) for a in angles]
        # A point on the axis stands for a whole row.
        rows.append(tuple(first + side % sides for side in range(_TURNED_SIDES)))
    ring = all(radius > 0.0 for radius, _ in profile)
    faces = [
        # Beside the axis two corners fall together and the face is a triangle.
        tuple(dict.fromkeys((low[i], low[i - 1], high[i - 1], high[i])))
        for low, high in pairwise((*rows, rows[0]) if ring else rows)
        for i in range(_TURNED_SIDES)
    ]
    return _solid(name, corners, faces, collection)


def copies(
    original: bpy.types.Object,
    places: Sequence[tuple[str, Point3]],
    collection: bpy.types.Collection,
) -> tuple[bpy.types.Object, ...]:
    """The original moved to every named place; the copies share one mesh."""
    from mathutils import Vector

    datum = original.location.copy()
    placed: list[bpy.types.Object] = []
    for index, (name, place) in enumerate(places):
        part = original if index == 0 else cast("bpy.types.Object", original.copy())
        if index > 0:
            collection.objects.link(part)
        part.name = name
        part.location = datum + Vector(place)
        placed.append(part)
    return tuple(placed)


def _solid(
    name: str,
    corners: Sequence[Point3],
    faces: Sequence[tuple[int, ...]],
    collection: bpy.types.Collection,
) -> bpy.types.Object:
    """An object around its own middle, with every face looking outwards."""
    import bmesh
    import bpy

    middle = tuple(
        (min(c[axis] for c in corners) + max(c[axis] for c in corners)) / 2.0
        for axis in range(3)
    )
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(
        [
            tuple(c - m for c, m in zip(corner, middle, strict=True))
            for corner in corners
        ],
        [],
        faces,
    )
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(
        bm, faces=list(cast(Iterable[bmesh.types.BMFace], bm.faces))
    )
    bm.to_mesh(mesh)
    bm.free()
    part = bpy.data.objects.new(name, mesh)
    part.location = middle
    collection.objects.link(part)
    return part
