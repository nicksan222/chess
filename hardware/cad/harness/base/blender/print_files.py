"""Writes the files for the print service, and reads each back before it counts.

Role: STL files in millimetres. X and Y are those of the assembly; the part lies on the
bed at Z 0, the way it is printed. A part in two colours gets one file as a whole and one
per colour, which fit together without moving them.
"""

from __future__ import annotations

from collections.abc import Generator, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from math import ceil
from pathlib import Path
from typing import cast

import bpy
from mathutils import Matrix

from cad.harness.base.blender import modeling, validation
from cad.harness.base.component import ColourChange, PrintableComponent, Skin
from cad.harness.base.stl import SIZE_TOLERANCE_MM, Corner, StlSolid
from shared.dimensions import Rect
from shared.dimensions.shapes import Point, Span

# The skin is measured this often. Smaller than any groove or pocket, and never on an edge.
_PROBE_PITCH_MM = 0.9
# What the two colours may differ from the whole: rounding along the cut.
_VOLUME_TOLERANCE_MM3 = 1.0
# Of a mesh coordinate after it has been moved to the bed.
_ROUNDING_MM = 0.001


@dataclass(frozen=True, slots=True)
class PrintFile:
    """What was read back from one file."""

    name: str
    size_mm: Corner
    volume_mm3: float
    triangles: int
    shells: int


def write_print_files(
    component: PrintableComponent, part: bpy.types.Object, output: Path
) -> tuple[PrintFile, ...]:
    """The files of one printed part; raises when one of them is not a sound solid."""
    with _lying_on_the_bed(part) as lying:
        name = component.output_name
        whole = _write(lying, output / f"{name}.stl")
        _require(f"{name}.stl", whole.faults(component.size_mm))
        if component.skin is not None:
            _require(f"{name}.stl", skin_faults(whole, component.skin))
        files = [_described(f"{name}.stl", whole)]
        if component.colour_change is not None:
            files += _write_colours(component, component.colour_change, lying, output)
            volume = files[1].volume_mm3 + files[2].volume_mm3
            if abs(volume - whole.volume_mm3) > _VOLUME_TOLERANCE_MM3:
                raise RuntimeError(f"{name}: the two colours are not the whole part")
    return tuple(files)


def skin_faults(solid: StlSolid, skin: Skin) -> tuple[str, ...]:
    """Places in a region with less material than the contract leaves."""
    thinnest = solid.thinnest_mm(_grid(skin.region))
    if thinnest < skin.thinnest_mm - SIZE_TOLERANCE_MM:
        return (f"{thinnest:.2f} mm thin instead of {skin.thinnest_mm:g} mm",)
    return ()


def _write_colours(
    component: PrintableComponent,
    change: ColourChange,
    lying: bpy.types.Object,
    output: Path,
) -> Iterator[PrintFile]:
    """The part below the change of colour, then the part above it."""
    width, depth, height = component.size_mm
    past = 1.0
    _level(lying, change.above_bed_mm)
    for colour, (low, high), cut, shells in (
        (change.below, (0.0, change.above_bed_mm), (-past, change.above_bed_mm), 1),
        # Light squares and the frame around them are one layer of separate pieces.
        (
            change.above,
            (change.above_bed_mm, height),
            (change.above_bed_mm, height + past),
            None,
        ),
    ):
        name = f"{component.output_name}-{colour}.stl"
        with _between_heights(lying, cut) as half:
            solid = _write(half, output / name)
        _require(name, solid.faults((width, depth, high - low), shells))
        yield _described(name, solid)


def _write(part: bpy.types.Object, path: Path) -> StlSolid:
    bpy.ops.object.select_all(action="DESELECT")
    part.select_set(True)
    bpy.context.view_layer.objects.active = part
    bpy.ops.wm.stl_export(
        filepath=str(path),
        export_selected_objects=True,
        ascii_format=False,
        global_scale=1.0,
        use_scene_unit=False,
        forward_axis="Y",
        up_axis="Z",
    )
    return StlSolid.read(path)


def _require(name: str, faults: tuple[str, ...]) -> None:
    if faults:
        raise RuntimeError(f"{name} is no sound print file: {'; '.join(faults)}")


def _described(name: str, solid: StlSolid) -> PrintFile:
    x, y, z = (round(side, 3) for side in solid.size_mm)
    return PrintFile(
        name,
        (x, y, z),
        round(solid.volume_mm3, 2),
        len(solid.triangles),
        len(solid.pieces),
    )


@contextmanager
def _copy_of(part: bpy.types.Object) -> Generator[bpy.types.Object]:
    """A copy with its place written into its mesh; the part itself stays as it is."""
    copy = cast(bpy.types.Object, part.copy())
    mesh = modeling.own_mesh(copy)
    mesh.transform(part.matrix_world)
    copy.matrix_world = Matrix.Identity(4)
    bpy.context.scene.collection.objects.link(copy)
    bpy.context.view_layer.update()
    try:
        yield copy
    finally:
        bpy.data.objects.remove(copy, do_unlink=True)
        bpy.data.meshes.remove(mesh)


@contextmanager
def _lying_on_the_bed(part: bpy.types.Object) -> Generator[bpy.types.Object]:
    with _copy_of(part) as copy:
        underside = validation.world_aabb(copy)[2][0]
        mesh = modeling.require_object_data(copy, bpy.types.Mesh)
        mesh.transform(Matrix.Translation((0.0, 0.0, -underside)))
        yield copy


def _level(part: bpy.types.Object, height: float) -> None:
    """Put faces that lie at a height exactly there, so that a cut leaves no slivers."""
    mesh = modeling.require_object_data(part, bpy.types.Mesh)
    for corner in cast(Iterable[bpy.types.MeshVertex], mesh.vertices):
        if abs(corner.co.z - height) < _ROUNDING_MM:
            corner.co.z = height


@contextmanager
def _between_heights(part: bpy.types.Object, z_mm: Span) -> Generator[bpy.types.Object]:
    with _copy_of(part) as copy:
        x_mm, y_mm, _ = validation.world_aabb(copy)
        slab = modeling.upright_solid(
            "Colour_Slab",
            modeling.Prism(Rect(*x_mm, *y_mm).grown(1.0), z_mm),
            bpy.context.scene.collection,
        )
        modeling.boolean_apply(copy, slab, "INTERSECT", solver="MANIFOLD")
        bpy.data.objects.remove(slab, do_unlink=True)
        yield copy


def _grid(region: Rect) -> Iterator[Point]:
    """Evenly spread places inside a region."""
    (width, depth), pitch = region.size_mm, _PROBE_PITCH_MM
    columns, rows = ceil(width / pitch), ceil(depth / pitch)
    for column in range(columns):
        for row in range(rows):
            yield (
                region.x0 + (column + 0.5) * width / columns,
                region.y0 + (row + 0.5) * depth / rows,
            )
