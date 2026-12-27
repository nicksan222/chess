"""Reusable Blender mesh, collection, boolean, and library helpers.

Role: the typed wrapper around Blender's operator API that every generator uses to
build parts: boxes and cylinders defined by their physical extents, batched boolean
cuts/unions, collections, and loading objects from another generated .blend. Several
helpers exist to guard silent Blender failure modes (see `rounded_box` and
`cut_batch`); the project README describes the two boolean traps.
"""

from collections.abc import Iterable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from itertools import combinations
from math import cos, pi, sin
from pathlib import Path
from typing import Protocol, TypeVar, cast

import bpy
from mathutils import Vector

from shared.dimensions import Rect, Shape
from shared.dimensions.shapes import Point, Span, gap

# Generic over the kind of object data (Mesh, Camera, ...) a caller expects.
ObjectData = TypeVar("ObjectData")

# Corners per quarter turn. A screw hole of 4 mm stays round to a few micrometres.
_QUARTER_TURN_STEPS = 16


@dataclass(frozen=True, slots=True)
class Prism:
    """An upright solid: a flat shape over a range of heights.

    `corner_radius_mm` rounds the upright edges of a rectangle. The level edges stay
    sharp, so a wall keeps its full thickness down to its foot and up to its end.
    """

    footprint: Shape
    z_mm: Span
    corner_radius_mm: float = 0.0


# Minimal typed views of what `bpy.data.libraries.load` yields (Blender's stubs do
# not model them).
class _LibrarySource(Protocol):
    objects: Sequence[str]


class _LibraryTarget(Protocol):
    objects: list[str | bpy.types.Object | None]


def active_object(operation: str) -> bpy.types.Object:
    """Return the operator result while narrowing Blender's optional context."""
    obj = bpy.context.object
    if obj is None:
        raise RuntimeError(f"Blender did not create an object during {operation}")
    return obj


def require_object(name: str) -> bpy.types.Object:
    """Look up a named object with a useful error instead of an untyped failure."""
    obj = bpy.data.objects.get(name)
    if obj is None:
        raise RuntimeError(f"Scene is missing required object: {name}")
    return obj


# Blender 4.5 embeds Python 3.11, so this cannot use PEP 695 type parameters.
def require_object_data(  # noqa: UP047
    obj: bpy.types.Object, data_type: type[ObjectData]
) -> ObjectData:
    """Narrow Object.data to the kind required by the caller."""
    data = obj.data
    if not isinstance(data, data_type):
        raise TypeError(f"{obj.name} does not contain {data_type.__name__} data")
    return data


def clear_scene() -> None:
    """Delete every object and collection so a generator starts from nothing."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in list(bpy.data.collections):
        bpy.data.collections.remove(collection)


def new_collection(name: str) -> bpy.types.Collection:
    """Create a collection linked under the scene root."""
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def move_to_collection(obj: bpy.types.Object, collection: bpy.types.Collection) -> None:
    """Make `collection` the object's only collection (unlink it from the others)."""
    for source in list(obj.users_collection):
        source.objects.unlink(obj)
    collection.objects.link(obj)


def rounded_box(  # noqa: PLR0913 -- runs only in Blender; call sites too numerous to regroup unverified
    name: str,
    dimensions: tuple[float, float, float],
    location: tuple[float, float, float],
    radius: float,
    collection: bpy.types.Collection,
    *,
    bevel_segments: int = 4,
) -> bpy.types.Object:
    """A box of `dimensions` centred at `location`, edges rounded by `radius` (0 = sharp)."""
    # A bevel wider than half the thinnest dimension folds through itself. The
    # result is not an error in Blender, it is a silently invalid mesh that only
    # surfaces later as a failed manifold check, so refuse it here instead.
    if radius > 0.0 and radius >= min(dimensions) / 2.0:
        raise ValueError(
            f"{name}: bevel radius {radius} mm needs a dimension over "
            f"{2.0 * radius} mm, but the box is {min(dimensions)} mm at its thinnest"
        )
    bpy.ops.mesh.primitive_cube_add(location=location)
    obj = active_object(f"creating box {name}")
    obj.name = name
    obj.dimensions = dimensions
    # Bake the scale into the mesh so later booleans and bevels see real dimensions.
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if radius > 0.0:
        bevel = obj.modifiers.new(name="Rounded edges", type="BEVEL")
        bevel.width = radius
        bevel.segments = bevel_segments
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=bevel.name)
    move_to_collection(obj, collection)
    return obj


def upright_solid(
    name: str, prism: Prism, collection: bpy.types.Collection
) -> bpy.types.Object:
    """The closed mesh of a prism, at its place in the assembly."""
    outline = _outline_points(name, prism)
    count = len(outline)
    vertices = [(x, y, z) for z in prism.z_mm for x, y in outline]
    # Counterclockwise as seen from outside, so every normal points out of the solid.
    faces = [
        tuple(reversed(range(count))),
        tuple(range(count, 2 * count)),
        *(
            (index, (index + 1) % count, (index + 1) % count + count, index + count)
            for index in range(count)
        ),
    ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    return obj


def _outline_points(name: str, prism: Prism) -> list[Point]:
    """The corners of a prism's footprint, counterclockwise from above."""
    shape, radius = prism.footprint, prism.corner_radius_mm
    if not isinstance(shape, Rect):
        steps = 4 * _QUARTER_TURN_STEPS
        return [
            _on_circle((shape.x, shape.y), shape.radius, index / steps)
            for index in range(steps)
        ]
    if radius <= 0.0:
        return [
            (shape.x0, shape.y0),
            (shape.x1, shape.y0),
            (shape.x1, shape.y1),
            (shape.x0, shape.y1),
        ]
    if radius >= min(shape.size_mm) / 2.0:
        raise ValueError(
            f"{name}: a corner radius of {radius} mm needs sides over {2.0 * radius} mm"
        )
    inner = shape.grown(-radius)
    corners = (
        (inner.x1, inner.y1),
        (inner.x0, inner.y1),
        (inner.x0, inner.y0),
        (inner.x1, inner.y0),
    )
    return [
        _on_circle(corner, radius, (quarter + step / _QUARTER_TURN_STEPS) / 4.0)
        for quarter, corner in enumerate(corners)
        for step in range(_QUARTER_TURN_STEPS + 1)
    ]


def _on_circle(centre: Point, radius: float, turns: float) -> Point:
    angle = 2.0 * pi * turns
    return (centre[0] + radius * cos(angle), centre[1] + radius * sin(angle))


def cut_prisms(
    body: bpy.types.Object,
    prisms: Iterable[Prism],
    name: str,
    construction: bpy.types.Collection,
) -> None:
    """Subtract prisms that stay clear of one another in a single pass."""
    _boolean_prisms(body, prisms, name, construction, "DIFFERENCE")


def add_prisms(
    body: bpy.types.Object,
    prisms: Iterable[Prism],
    name: str,
    construction: bpy.types.Collection,
) -> None:
    """Join prisms that stay clear of one another to the body in a single pass."""
    _boolean_prisms(body, prisms, name, construction, "UNION")


def _boolean_prisms(
    body: bpy.types.Object,
    prisms: Iterable[Prism],
    name: str,
    construction: bpy.types.Collection,
    operation: str,
) -> None:
    """Apply one batch with the solver that keeps a closed solid closed.

    The exact solver splits the large flat faces of a body again at every pass, until it
    loses one of the slivers.
    """
    prisms = tuple(prisms)
    # Where operands of one batch overlap, the solver removes or adds the shared part
    # twice without a word.
    for first, second in combinations(prisms, 2):
        if not _apart(first, second):
            raise ValueError(f"{name}: {first} and {second} overlap; use two batches")
    operands = [
        upright_solid(f"{name}_{index:02d}", prism, construction)
        for index, prism in enumerate(prisms)
    ]
    _boolean_batch(body, operands, name, operation, solver="MANIFOLD")
    _drop_empty_material_slots(body)


def _drop_empty_material_slots(body: bpy.types.Object) -> None:
    """The solver puts faces in an empty slot, where a colour added later misses them."""
    slots = require_object_data(body, bpy.types.Mesh).materials
    # The stubs leave out that a slot can be empty.
    materials = cast(list[bpy.types.Material | None], list(slots))
    for index in reversed(range(len(materials))):
        if materials[index] is None:
            slots.pop(index=index)


def _apart(first: Prism, second: Prism) -> bool:
    (low, high), (other_low, other_high) = first.z_mm, second.z_mm
    return (
        gap(first.footprint, second.footprint) > 0.0
        or other_low > high
        or low > other_high
    )


def box_between(
    name: str,
    bounds: tuple[float, float, float, float, float, float],
    collection: bpy.types.Collection,
    radius: float = 0.0,
) -> bpy.types.Object:
    """A box defined by its own extents rather than a centre and a size.

    A cutter that breaks a surface has to overhang it. Sizing from explicit
    bounds is what keeps a cutter face from landing exactly on the face it
    crosses, where a coplanar pair defeats the exact boolean solver.
    """
    x0, x1, y0, y1, z0, z1 = bounds
    return rounded_box(
        name,
        (x1 - x0, y1 - y0, z1 - z0),
        ((x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0),
        radius,
        collection,
    )


def cut_batch(
    body: bpy.types.Object,
    cutters: list[bpy.types.Object],
    name: str,
    *,
    solver: str = "EXACT",
) -> None:
    """Join cutters into one operand and subtract them in a single pass.

    Parts here carry hundreds of features, and one solver call each would
    dominate the build.

    Every cutter in a batch must be disjoint from the others. Joining is a mesh
    concatenation, not a union, so overlapping members produce a
    self-intersecting operand and the exact solver deletes the body outright
    rather than reporting a problem. Features that overlap each other, such as
    crossing grooves or a screw shaft and its head recess, belong in separate
    batches.
    """
    _boolean_batch(body, cutters, name, "DIFFERENCE", solver=solver)


def union_batch(
    body: bpy.types.Object, additions: list[bpy.types.Object], name: str
) -> None:
    """Join additions into one operand and union them in a single pass.

    The same disjointness rule as `cut_batch` applies.
    """
    _boolean_batch(body, additions, name, "UNION")


def _boolean_batch(
    body: bpy.types.Object,
    operands: list[bpy.types.Object],
    name: str,
    operation: str,
    *,
    solver: str = "EXACT",
) -> None:
    """Join `operands`, apply them to `body` as one boolean, then discard them."""
    if not operands:
        return
    bpy.ops.object.select_all(action="DESELECT")
    for operand in operands:
        operand.select_set(True)
    bpy.context.view_layer.objects.active = operands[0]
    if len(operands) > 1:
        bpy.ops.object.join()
    combined = active_object(f"joining boolean operand {name}")
    combined.name = name
    boolean_apply(body, combined, operation, solver=solver)
    bpy.data.objects.remove(combined, do_unlink=True)


def cylinder(  # noqa: PLR0913 -- runs only in Blender; call sites too numerous to regroup unverified
    name: str,
    diameter: float,
    height: float,
    location: tuple[float, float, float],
    collection: bpy.types.Collection,
    *,
    vertices: int = 64,
) -> bpy.types.Object:
    """A vertical cylinder of `diameter` and `height` centred at `location`."""
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=diameter / 2.0,
        depth=height,
        location=location,
    )
    obj = active_object(f"creating cylinder {name}")
    obj.name = name
    move_to_collection(obj, collection)
    return obj


def cylinder_between(  # noqa: PLR0913, PLR0917 -- runs only in Blender; call sites too numerous to regroup unverified
    name: str,
    diameter: float,
    position: tuple[float, float],
    bottom: float,
    top: float,
    collection: bpy.types.Collection,
    *,
    vertices: int = 64,
) -> bpy.types.Object:
    """A vertical cylinder defined by its physical bottom and top faces."""
    return cylinder(
        name,
        diameter,
        top - bottom,
        (*position, (bottom + top) / 2.0),
        collection,
        vertices=vertices,
    )


def boolean_apply(
    body: bpy.types.Object,
    operand: bpy.types.Object,
    operation: str,
    *,
    solver: str = "EXACT",
) -> None:
    """Apply one boolean (`DIFFERENCE`/`UNION`) of `operand` to `body`.

    Uses the EXACT solver, which is robust for these parts but slow and fails badly
    on self-intersecting operands (overlapping batch members) or faces coplanar with
    the body (hence the batching rules above).
    """
    modifier = body.modifiers.new(
        name=f"{operation.title()} {operand.name}", type="BOOLEAN"
    )
    modifier.operation = operation
    modifier.solver = solver
    modifier.object = operand
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    body.select_set(False)


def point_at(obj: bpy.types.Object, target: Vector) -> None:
    """Rotate a camera or light so its local -Z points at `target`, local Y as up."""
    obj.rotation_euler = (
        (target - obj.location)
        .to_track_quat("-Z", "Y")
        .to_euler("XYZ", obj.rotation_euler)
    )


def load_objects(
    blend_path: Path,
    object_names: tuple[str, ...],
) -> dict[str, bpy.types.Object]:
    """Load exact named source objects from a generated Blender library."""
    load_context = cast(
        AbstractContextManager[tuple[_LibrarySource, _LibraryTarget]],
        bpy.data.libraries.load(str(blend_path), link=False),
    )
    with load_context as (data_from, data_to):
        missing = set(object_names) - set(data_from.objects)
        if missing:
            raise RuntimeError(f"{blend_path} is missing objects: {sorted(missing)}")
        requested: list[str | bpy.types.Object | None] = list(object_names)
        data_to.objects = requested

    loaded: dict[str, bpy.types.Object] = {}
    for name, obj in zip(object_names, data_to.objects, strict=True):
        if not isinstance(obj, bpy.types.Object):
            raise RuntimeError(f"{blend_path} returned no object for {name}")
        loaded[name] = obj
    return loaded
