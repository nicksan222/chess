"""The rendered views of the finished assembly: what they show and how they frame it."""

import sys
import tempfile
import unittest
from pathlib import Path
from typing import cast

from shared import dimensions


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class ViewsTest(unittest.TestCase):
    def test_finished_and_open_views_keep_the_electronics_visible(self) -> None:
        import bpy
        from mathutils import Vector

        from cad.harness.base.blender.render import render_views

        electronics = bpy.data.collections["ELECTRONICS_REFERENCE"]
        plate = bpy.data.objects["Printable_Tile_Plate"]
        seated = plate.location.copy()
        camera = bpy.data.objects["Camera_Render"]
        fill = bpy.data.objects["Fill_Light"]
        fill_data = fill.data
        finished_camera = (Vector((350, -450, 420)), 36.0)
        original_energy = fill_data.energy
        visibility: list[bool] = []
        energies: list[float] = []

        def capture(*args: object, **kwargs: object) -> None:
            visibility.append(not electronics.hide_render)
            energies.append(fill_data.energy)

        with tempfile.TemporaryDirectory() as directory:
            render_views(plate, electronics, Path(directory), render_still=capture)
        self.assertEqual(visibility, [True, True])
        self.assertEqual(energies[0], original_energy)
        self.assertGreater(energies[1], original_energy)
        self.assertEqual(plate.location, seated)
        self.assertEqual(camera.location, finished_camera[0])
        self.assertEqual(camera.data.lens, finished_camera[1])
        self.assertEqual(fill_data.energy, original_energy)
        self.assertEqual(
            bpy.context.scene.render.filepath, "//board-assembly-finished.png"
        )

    def test_render_failure_restores_the_finished_view(self) -> None:
        import bpy

        from cad.harness.base.blender.render import render_views

        electronics = bpy.data.collections["ELECTRONICS_REFERENCE"]
        plate = bpy.data.objects["Printable_Tile_Plate"]
        seated = plate.location.copy()
        camera = bpy.data.objects["Camera_Render"]
        fill = bpy.data.objects["Fill_Light"]
        original_energy = fill.data.energy
        calls = 0

        def fail_open_view() -> None:
            nonlocal calls
            calls += 1
            if calls == 2:
                raise RuntimeError("render failed")

        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaisesRegex(RuntimeError, "render failed"),
        ):
            render_views(
                plate, electronics, Path(directory), render_still=fail_open_view
            )
        self.assertEqual(calls, 2)
        self.assertEqual(plate.location, seated)
        self.assertFalse(electronics.hide_render)
        self.assertEqual(tuple(camera.location), (350, -450, 420))
        self.assertEqual(camera.data.lens, 36)
        self.assertEqual(fill.data.energy, original_energy)
        self.assertEqual(
            bpy.context.scene.render.filepath, "//board-assembly-finished.png"
        )

    def test_reopened_assembly_defaults_to_the_finished_view(self) -> None:
        import bpy
        from mathutils import Vector

        plate = bpy.data.objects["Printable_Tile_Plate"]
        electronics = bpy.data.collections["ELECTRONICS_REFERENCE"]
        camera = bpy.data.objects["Camera_Render"]
        fill = bpy.data.objects["Fill_Light"]
        floor = bpy.data.objects["Studio_Floor"]
        self.assertEqual(
            plate.location,
            Vector(
                (
                    0,
                    dimensions.TILE_PLATE_CENTER_Y_MM,
                    dimensions.CASE_HEIGHT_MM - dimensions.TILE_PLATE_THICKNESS_MM / 2,
                )
            ),
        )
        self.assertFalse(electronics.hide_render)
        self.assertEqual(camera.location, Vector((350, -450, 420)))
        self.assertEqual(camera.data.lens, 36)
        self.assertGreaterEqual(camera.data.clip_end, 5_000)
        self.assertEqual(fill.data.energy, 1_050_000)
        self.assertGreaterEqual(floor.dimensions.x, 5_000)
        self.assertGreaterEqual(floor.dimensions.y, 5_000)
        self.assertEqual(
            bpy.context.scene.render.filepath, "//board-assembly-finished.png"
        )

    def test_both_views_frame_the_complete_board_with_margin(self) -> None:
        import bpy
        from bpy_extras.object_utils import world_to_camera_view
        from mathutils import Vector

        from cad.harness.base.blender.render import render_views

        scene = bpy.context.scene
        plate = bpy.data.objects["Printable_Tile_Plate"]
        case = bpy.data.objects["Printable_Board_Case"]
        views: list[str] = []

        def capture() -> None:
            bpy.context.view_layer.update()
            camera = bpy.data.objects["Camera_Render"]
            views.append(Path(scene.render.filepath).name)
            for part in (case, plate):
                for corner in cast(
                    tuple[tuple[float, float, float], ...], part.bound_box
                ):
                    point = world_to_camera_view(
                        scene, camera, cast(Vector, part.matrix_world @ Vector(corner))
                    )
                    with self.subTest(view=views[-1], part=part.name, corner=corner):
                        self.assertGreater(point.z, 0)
                        for coordinate in (point.x, point.y):
                            self.assertGreaterEqual(coordinate, 0.03)
                            self.assertLessEqual(coordinate, 0.97)

        with tempfile.TemporaryDirectory() as directory:
            render_views(
                plate,
                bpy.data.collections["ELECTRONICS_REFERENCE"],
                Path(directory),
                render_still=capture,
            )
        self.assertEqual(
            views, ["board-assembly-finished.png", "board-assembly-open.png"]
        )
