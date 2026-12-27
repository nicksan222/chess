"""Takes pictures of parts: floor, light and camera set up around whatever is shown.

Role: presentation only, nothing here touches a mesh. The studio grows with its subject, so
a cover of a few centimetres and a whole board are lit and framed alike. To look at an
underside the studio is turned over, not the product.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from math import pi
from pathlib import Path
from typing import cast

import bpy
from mathutils import Matrix, Vector

from cad.harness.base.blender import materials, modeling, validation
from cad.harness.base.path import Offset

COLLECTION = "PRESENTATION"
# Every picture leaves this much of its width and height free around the subject.
MARGIN = 0.04
_LENS_MM = 60.0
_SAMPLES = 16

# Name, direction from the subject, brightness and size, the last as a share of its reach.
_LIGHTS = (
    ("Key_Light", (0.9, -0.7, 1.7), 7.0, 1.6),
    ("Fill_Light", (-1.5, -0.9, 1.1), 3.0, 2.0),
    ("Rim_Light", (0.2, 1.6, 1.2), 4.0, 1.4),
)
_FLOOR = ("Studio floor", (0.42, 0.43, 0.45, 1.0), 0.7)
_SKY = (0.62, 0.66, 0.72, 1.0)
_SKY_STRENGTH = 0.55


def set_up(
    subject: Sequence[bpy.types.Object],
    towards_camera: Offset,
    size_px: tuple[int, int],
    *,
    turned_over: bool = False,
) -> None:
    """Replace the studio by one around the subject; `towards_camera` is a direction."""
    _tear_down()
    _configure(size_px)
    bpy.context.view_layer.update()
    corners = [
        Vector((x, y, z))
        for part in subject
        for x_mm, y_mm, z_mm in (validation.world_aabb(part),)
        for x in x_mm
        for y in y_mm
        for z in z_mm
    ]
    low = Vector([min(corner[axis] for corner in corners) for axis in range(3)])
    high = Vector([max(corner[axis] for corner in corners) for axis in range(3)])
    frame = Matrix.Translation((low + high) / 2.0)
    if turned_over:
        frame @= Matrix.Rotation(pi, 4, "X")
    reach = (high - low).length / 2.0
    collection = modeling.new_collection(COLLECTION)
    _floor(frame, (high - low).z / 2.0, reach, collection)
    _lights(frame, reach, collection)
    _camera(frame, Vector(towards_camera).normalized(), corners, collection)
    bpy.context.view_layer.update()


def take_picture(path: Path) -> None:
    """Render what the camera sees into one PNG."""
    bpy.context.scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def _tear_down() -> None:
    old = bpy.data.collections.get(COLLECTION)
    if old is None:
        return
    for part in cast(Iterable[bpy.types.Object], list(old.objects)):
        bpy.data.objects.remove(part, do_unlink=True)
    bpy.data.collections.remove(old)


def _configure(size_px: tuple[int, int]) -> None:
    """Path tracing on the processor: soft shadows, and no display is needed."""
    scene = bpy.context.scene
    render = scene.render
    render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = _SAMPLES
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = "OPENIMAGEDENOISE"
    render.resolution_x, render.resolution_y = size_px
    render.resolution_percentage = 100
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.color_depth = "8"
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.get("Studio") or bpy.data.worlds.new("Studio")
    scene.world = world
    world.use_nodes = True
    background = world.node_tree.nodes.get("Background")
    background.inputs["Color"].default_value = _SKY
    background.inputs["Strength"].default_value = _SKY_STRENGTH


def _floor(
    frame: Matrix, half_height: float, reach: float, collection: bpy.types.Collection
) -> None:
    """A sheet just under the lowest point, so wide that no picture shows its edge."""
    side, gap = 40.0 * reach, 0.001 * reach
    mesh = bpy.data.meshes.new("Studio_Floor")
    mesh.from_pydata(
        [
            (x, y, 0.0)
            for x, y in ((-side, -side), (side, -side), (side, side), (-side, side))
        ],
        [],
        [(0, 1, 2, 3)],
    )
    name, colour, roughness = _FLOOR
    mesh.materials.append(
        bpy.data.materials.get(name) or materials.solid(name, colour, roughness)
    )
    floor = bpy.data.objects.new("Studio_Floor", mesh)
    floor.matrix_world = frame @ Matrix.Translation((0.0, 0.0, -half_height - gap))
    collection.objects.link(floor)


def _lights(frame: Matrix, reach: float, collection: bpy.types.Collection) -> None:
    for name, direction, brightness, size in _LIGHTS:
        data = cast(bpy.types.AreaLight, bpy.data.lights.new(name, "AREA"))
        place = Vector(direction) * reach * 2.0
        data.shape = "DISK"
        data.size = size * reach
        # Light falls off with the square of its distance.
        data.energy = brightness * place.length_squared
        light = bpy.data.objects.new(name, data)
        light.matrix_world = frame @ _looking_back_from(place)
        collection.objects.link(light)


def _camera(
    frame: Matrix,
    direction: Vector,
    corners: Sequence[Vector],
    collection: bpy.types.Collection,
) -> None:
    """As close as the margin allows."""
    data = bpy.data.cameras.new("Camera_Render")
    data.lens = _LENS_MM
    camera = bpy.data.objects.new("Camera_Render", data)
    camera.matrix_world = frame @ _looking_back_from(direction)
    collection.objects.link(camera)
    scene = bpy.context.scene
    scene.camera = camera
    bpy.context.view_layer.update()
    data.lens = _LENS_MM / (1.0 - 2.0 * MARGIN)
    place, _ = camera.camera_fit_coords(
        bpy.context.evaluated_depsgraph_get(), [value for c in corners for value in c]
    )
    data.lens = _LENS_MM
    camera.location = place
    distance = (camera.location - frame.translation).length
    data.clip_start, data.clip_end = distance / 1000.0, distance * 100.0


def _looking_back_from(place: Vector) -> Matrix:
    """The place of a camera or lamp whose own -Z looks at the origin, with Y upwards."""
    turned = (place * -1.0).to_track_quat("-Z", "Y").to_matrix().to_4x4()
    return Matrix.Translation(place) @ turned
