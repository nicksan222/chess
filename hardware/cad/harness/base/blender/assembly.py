"""Builds every printed part once, then puts the product together from the saved parts.

Role: the steps between the definitions and the checked files. The assembly loads the very
meshes that are printed, so a picture or a fit check can never show another shape.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import bpy

from cad.harness.base.blender import modeling, validation
from cad.harness.base.blender.fit import FitReport, fit_bodies, seated_fit
from cad.harness.base.component import Component, PrintableComponent
from shared import dimensions

COLLECTIONS = PRINTED, BOUGHT = "PRINTED_PARTS", "BOUGHT_PARTS"


def new_scene(name: str) -> bpy.types.Scene:
    """An empty file in which one unit is a millimetre."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # No `.blend1` backup beside a saved model.
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.name = name
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "MILLIMETERS"
    scene.unit_settings.scale_length = dimensions.BLENDER_SCALE_LENGTH
    return scene


def save_printed_part(part: PrintableComponent, output: Path) -> bpy.types.Object:
    """Build one printed part, check its mesh and save it as its own model."""
    new_scene(part.reference)
    construction = modeling.new_collection("CONSTRUCTION")
    objects = part.build(modeling.new_collection("PRINTABLE_PART"), construction)
    if len(objects) != 1 or objects[0].name != part.reference:
        raise RuntimeError(
            f"{part.reference}: a printed part must own exactly one named mesh"
        )
    (mesh,) = objects
    bpy.context.view_layer.update()
    validation.validate_fdm_part(mesh, part.build_volume_mm)
    bpy.data.collections.remove(construction)
    bpy.ops.wm.save_as_mainfile(filepath=str(output / f"{part.output_name}.blend"))
    return mesh


def assemble(components: Iterable[Component], output: Path) -> FitReport:
    """Seat every part in one new scene and refuse parts that claim the same space."""
    new_scene("Assembled board")
    printed = modeling.new_collection(PRINTED)
    bought = modeling.new_collection(BOUGHT)
    construction = modeling.new_collection("CONSTRUCTION")
    for part in components:
        if isinstance(part, PrintableComponent):
            objects = (_load_printed_part(part, output, printed),)
        else:
            objects = part.build(bought, construction)
        if tuple(obj.name for obj in objects) != part.object_names:
            raise RuntimeError(f"{part.reference}: object names differ from its list")
    bpy.data.collections.remove(construction)
    bpy.context.view_layer.update()
    bodies = fit_bodies((*printed.all_objects, *bought.all_objects))
    _weld_once(bodies)
    report = seated_fit(bodies)
    if report.collisions:
        raise RuntimeError(f"Seated parts share space: {report.collisions}")
    return report


def _load_printed_part(
    part: PrintableComponent, output: Path, collection: bpy.types.Collection
) -> bpy.types.Object:
    name = part.reference
    model = output / f"{part.output_name}.blend"
    mesh = modeling.load_objects(model, (name,))[name]
    collection.objects.link(mesh)
    mesh["physical_reference"] = name
    return mesh


def _weld_once(bodies: Iterable[bpy.types.Object]) -> None:
    """Refuse an open solid; copies of one part share their mesh."""
    by_mesh = {
        modeling.require_object_data(body, bpy.types.Mesh).name: body for body in bodies
    }
    for body in by_mesh.values():
        validation.weld_solid(body)
