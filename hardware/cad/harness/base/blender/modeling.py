"""Reusable Blender mesh, collection, boolean, and library helpers.

Role: the typed wrapper around Blender's operator API that every generator uses to
build parts: upright prisms at their place in the assembly, batched booleans,
collections, and loading objects from another generated .blend. The boolean helpers
guard against faults that Blender does not report (see `cut_prisms` and `cut_batch`);
the README of `hardware/cad` describes the two traps.
"""

from collections.abc import Iterable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from itertools import combinations
from math import cos, pi, sin
from pathlib import Path
from typing import Protocol, TypeVar, cast

import bpy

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


# Blender 4.5 embeds Python 3.11, so this cannot use PEP 695 type parameters.
def require_object_data(  # noqa: UP047
    obj: bpy.types.Object, data_type: type[ObjectData]
) -> ObjectData:
    """Narrow Object.data to the kind required by the caller."""
    data = obj.data
    if not isinstance(data, data_type):
        raise TypeError(f"{obj.name} does not contain {data_type.__name__} data")
    return data


def own_mesh(copy: bpy.types.Object) -> bpy.types.Mesh:
    """Give a copied object a mesh of its own, which can change without the original."""
    mesh = cast(bpy.types.Mesh, require_object_data(copy, bpy.types.Mesh).copy())
    copy.data = mesh
    return mesh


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


def _boolean_batch(
    body: bpy.types.Object,
    operands: list[bpy.types.Object],
    name: str,
    operation: str,
    *,
    solver: str,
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


def boolean_apply(
    body: bpy.types.Object,
    operand: bpy.types.Object,
    operation: str,
    *,
    solver: str,
) -> None:
    """Apply one boolean (`DIFFERENCE`, `UNION` or `INTERSECT`) of `operand` to `body`.

    `MANIFOLD` is the solver for large bodies; `_boolean_prisms` says why. `EXACT` fails
    badly on self-intersecting operands (overlapping batch members) and on faces coplanar
    with the body (hence the batching rules above).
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
