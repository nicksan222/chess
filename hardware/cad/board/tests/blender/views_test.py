"""The published pictures: what they show, how they frame it, and what they leave behind."""

from __future__ import annotations

import sys
import unittest
from collections.abc import Iterable
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, cast

from cad.board.views import FINISHED, VIEWS, View

if TYPE_CHECKING:
    import bpy

Frame = tuple[float, float, float, float]


def frame(parts: Iterable[bpy.types.Object]) -> Frame:
    """Left, right, bottom and top of the parts, as shares of the picture."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    scene, camera = bpy.context.scene, bpy.data.objects["Camera_Render"]
    points = [
        world_to_camera_view(
            scene, camera, cast(Vector, part.matrix_world @ Vector(corner))
        )
        for part in parts
        for corner in cast(tuple[tuple[float, float, float], ...], part.bound_box)
    ]
    if min(point.z for point in points) <= 0.0:
        raise ValueError("Something in the picture is behind the camera")
    across, up = [p.x for p in points], [p.y for p in points]
    return (min(across), max(across), min(up), max(up))


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class ViewsTest(unittest.TestCase):
    saved: ClassVar[Frame]

    @classmethod
    def setUpClass(cls) -> None:
        """Look through the saved camera before a test sets another one up."""
        from cad.board.worker import assembled_objects

        cls.saved = frame(part for part in assembled_objects() if part.type == "MESH")

    def assert_well_framed(self, frame: Frame) -> None:
        left, right, bottom, top = frame
        for edge in (left, 1.0 - right, bottom, 1.0 - top):
            self.assertGreaterEqual(edge, 0.03)
        self.assertGreater(max(right - left, top - bottom), 0.85)

    def test_every_view_fills_the_picture_and_leaves_a_margin(self) -> None:
        from cad.board.worker import posed

        for view in VIEWS:
            with self.subTest(view=view.name), posed(view) as visible:
                self.assert_well_framed(frame(visible))

    def test_a_camera_that_moved_is_noticed(self) -> None:
        import bpy

        from cad.board.worker import posed

        with posed(FINISHED) as visible:
            bpy.data.objects["Camera_Render"].location.x += 60.0
            bpy.context.view_layer.update()
            with self.assertRaises(AssertionError):
                self.assert_well_framed(frame(visible))

    def visible_names(self, view: View) -> set[str]:
        from cad.board.worker import posed

        with posed(view) as visible:
            return {part.name for part in visible}

    def test_each_view_shows_what_it_is_named_after(self) -> None:
        case, plate, cover = (
            "Printable_Board_Case",
            "Printable_Tile_Plate",
            "Printable_Hatch_Cover",
        )
        views = {view.name: self.visible_names(view) for view in VIEWS}
        self.assertEqual(views["tile-plate"], {plate})
        self.assertEqual(views["tile-plate-underside"], {plate})
        self.assertEqual(views["hatch-cover"], {cover})
        self.assertIn(case, views["board-case"])
        self.assertNotIn(plate, views["board-case"])
        for name, parts in views.items():
            with self.subTest(view=name):
                # Space that is only reserved is no part of the product.
                self.assertFalse([p for p in parts if "Reserve" in p])
                if name.startswith("board-assembly"):
                    self.assertLessEqual({case, plate, cover, "PCB_Substrate"}, parts)

    def test_the_layers_of_the_open_board_are_apart(self) -> None:
        import bpy

        from cad.board.worker import posed
        from cad.harness.base.blender.validation import world_aabb

        view = next(view for view in VIEWS if view.lifts)
        layers = (
            "Printable_Hatch_Cover",
            "Printable_Board_Case",
            "PCB_Substrate",
            "Proxy_Display_Module_Glass",
            "Printable_Tile_Plate",
        )
        with posed(view):
            heights = [world_aabb(bpy.data.objects[name])[2] for name in layers]
        for (_, below), (above, _) in pairwise(heights):
            self.assertGreater(above, below)

    def test_every_part_is_back_on_its_seat_after_a_failed_picture(self) -> None:
        import bpy

        from cad.board.worker import assembled_objects, take_pictures

        def state() -> list[tuple[str, tuple[float, ...], bool]]:
            bpy.context.view_layer.update()
            return [
                (part.name, tuple(part.matrix_world.translation), part.hide_render)
                for part in assembled_objects()
            ]

        before, taken = state(), list[str]()

        def fail_after_the_open_view(path: Path) -> None:
            taken.append(path.name)
            if path.name == "board-assembly-open.png":
                self.assertNotEqual(state(), before)
                raise RuntimeError("no picture")

        with self.assertRaisesRegex(RuntimeError, "no picture"):
            take_pictures(Path(), fail_after_the_open_view)
        self.assertEqual(state(), before)
        self.assertEqual(len(taken), 2)

    def test_the_published_file_opens_with_the_finished_board(self) -> None:
        self.assert_well_framed(self.saved)


if __name__ == "__main__":
    unittest.main()
