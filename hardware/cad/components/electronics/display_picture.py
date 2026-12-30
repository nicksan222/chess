"""The menu on the glass: a screenshot that the firmware's own tests check."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from shared import dimensions as d
from shared.components.touchscreen import TOUCHSCREEN_PICTURE_SIZE_MM

if TYPE_CHECKING:
    import bpy

SCREENSHOT = (
    Path(__file__).resolve().parents[4]
    / "apps/firmware/tests/display/screenshots/main-menu.png"
)
# White reads the menu along the long side of the picture, which lies along X.
_PICTURE_HEIGHT_MM, _PICTURE_WIDTH_MM = TOUCHSCREEN_PICTURE_SIZE_MM
# Outside the picture, where the glass stays black.
_OFF_THE_PICTURE = (-1.0, -1.0)


def show_menu(glass: bpy.types.Object) -> None:
    """Light the front of the glass with the menu, upright for the player at -X."""
    import bpy

    from cad.harness.base.blender import modeling

    mesh = modeling.require_object_data(glass, bpy.types.Mesh)
    mesh.materials.clear()
    mesh.materials.append(_lit_glass())
    # The solid may bring a mapping of its own, which would be used instead.
    while mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers[0])
    layer = mesh.uv_layers.new(name="Menu picture")
    front = max(face.center.z for face in mesh.polygons)
    x0 = d.SCREEN_PICTURE_CENTRE_MM[0] - _PICTURE_HEIGHT_MM / 2.0 - glass.location.x
    y1 = d.SCREEN_PICTURE_CENTRE_MM[1] + _PICTURE_WIDTH_MM / 2.0 - glass.location.y
    for face in mesh.polygons:
        for index in face.loop_indices:
            corner = mesh.vertices[mesh.loops[index].vertex_index].co
            layer.data[index].uv = (
                (
                    (y1 - corner.y) / _PICTURE_WIDTH_MM,
                    (corner.x - x0) / _PICTURE_HEIGHT_MM,
                )
                if face.center.z == front
                else _OFF_THE_PICTURE
            )


def _lit_glass() -> bpy.types.Material:
    """Black glass that glows where the picture is."""
    import bpy

    from cad.harness.base.blender import materials

    material = materials.solid("Screen glass", (0.004, 0.004, 0.005, 1.0), 0.08)
    image = bpy.data.images.load(str(SCREENSHOT))
    # Kept inside the file, so it opens anywhere and names no folder of this machine.
    image.pack()
    image.filepath_raw = f"//{SCREENSHOT.name}"
    tree = material.node_tree
    texture = tree.nodes.new("ShaderNodeTexImage")
    texture.image = image
    # Nothing is repeated beyond the edge of the picture.
    texture.extension = "CLIP"
    shader = tree.nodes["Principled BSDF"]
    tree.links.new(texture.outputs["Color"], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = 1.0
    return material
