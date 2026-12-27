"""Inspect the real imported KiCad assembly and its off-board components."""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path
from typing import TYPE_CHECKING, cast

from cad.components.electronics.off_board import off_board_parts
from cad.harness.base.pcb import PcbSnapshot
from shared import dimensions

if TYPE_CHECKING:
    import bpy


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class ElectronicsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import bpy

        cls.snapshot = PcbSnapshot.read(
            Path(bpy.data.filepath).parent / "pcb-components.json"
        )

    def bounds(self, obj: bpy.types.Object) -> tuple[tuple[float, float], ...]:
        from mathutils import Vector

        points = [
            cast(Vector, obj.matrix_world @ Vector(corner))
            for corner in cast(tuple[tuple[float, float, float], ...], obj.bound_box)
        ]
        return tuple(
            (min(p[axis] for p in points), max(p[axis] for p in points))
            for axis in range(3)
        )

    def test_every_component_is_imported_at_its_pcb_position_and_side(self) -> None:
        import bpy

        for part in self.snapshot.parts:
            with self.subTest(reference=part.reference):
                node = bpy.data.objects[f"PCB_{part.reference}"]
                self.assertEqual(node["source"], "chess-board.glb")
                self.assertAlmostEqual(
                    node.matrix_world.translation.x, part.position_mm[0], places=3
                )
                self.assertAlmostEqual(
                    node.matrix_world.translation.y, part.position_mm[1], places=3
                )
                body = bpy.data.objects[f"PCB_{part.reference}_Body"]
                bounds = self.bounds(body)
                if part.bottom:
                    self.assertLess(bounds[2][1], dimensions.PCB_UNDERSIDE_Z_MM)
                else:
                    self.assertGreater(bounds[2][0], dimensions.PCB_UNDERSIDE_Z_MM)
                local = cast(tuple[tuple[float, float, float], ...], body.bound_box)
                expected = part.housing_mm or part.body_mm
                for axis in range(3):
                    self.assertAlmostEqual(
                        max(p[axis] for p in local) - min(p[axis] for p in local),
                        expected[axis],
                        places=3,
                    )
                angle = math.radians(part.rotation_degrees)
                width = (
                    abs(math.cos(angle)) * expected[0]
                    + abs(math.sin(angle)) * expected[1]
                )
                height = (
                    abs(math.sin(angle)) * expected[0]
                    + abs(math.cos(angle)) * expected[1]
                )
                self.assertAlmostEqual(bounds[0][1] - bounds[0][0], width, places=3)
                self.assertAlmostEqual(bounds[1][1] - bounds[1][0], height, places=3)
                self.assertAlmostEqual(
                    sum(bounds[0]) / 2, part.position_mm[0], places=3
                )
                self.assertAlmostEqual(
                    sum(bounds[1]) / 2, part.position_mm[1], places=3
                )

    def test_substrate_has_the_exported_outline_and_mounting_holes(self) -> None:
        import bpy
        from mathutils import Vector

        board = bpy.data.objects["PCB_Substrate"]
        bounds = self.bounds(board)
        self.assertAlmostEqual(
            bounds[0][1] - bounds[0][0], dimensions.PCB_SIZE_MM[0], places=3
        )
        self.assertAlmostEqual(
            bounds[1][1] - bounds[1][0], dimensions.PCB_SIZE_MM[1], places=3
        )
        self.assertAlmostEqual(bounds[2][0], dimensions.PCB_UNDERSIDE_Z_MM, places=3)
        for x, y in dimensions.PCB_SUPPORT_POSITIONS_MM:
            origin = board.matrix_world.inverted() @ Vector(
                (x, y, dimensions.PCB_TOP_Z_MM + 1)
            )
            hit, _, _, _ = board.ray_cast(
                cast(Vector, origin), Vector((0, 0, -1)), distance=5
            )
            self.assertFalse(
                hit, "Imported mounting hole must pass through the substrate"
            )

    def test_import_contains_native_copper_and_artwork(self) -> None:
        import bpy

        artwork = [
            obj
            for obj in bpy.data.objects
            if obj.name.startswith("PCB_Artwork_") and obj.type == "MESH"
        ]
        self.assertGreater(len(artwork), 0)
        self.assertTrue(
            all(cast(str, obj["source"]) == "chess-board.glb" for obj in artwork)
        )
        self.assertFalse(bpy.data.objects["PCB_Assembly"]["geometry_rebuilt"])

    def test_the_assembly_holds_every_part_beside_the_circuit_board(self) -> None:
        import bpy

        for part in off_board_parts():
            for name in part.object_names:
                self.assertIn(name, bpy.data.objects)

    def test_host_and_screen_keep_the_shared_placements(self) -> None:
        import bpy

        model = dimensions.PI_REFERENCE_MODEL
        host = dimensions.pi_on_board_rect(model.board_box, model)
        top = dimensions.PI_TOP_FACE_Z_MM
        glass = dimensions.SCREEN_GLASS_MM
        front = dimensions.SCREEN_GLASS_FRONT_Z_MM
        for name, rect, height in (
            ("Proxy_Host_Board", host, top),
            ("Proxy_Display_Module_Glass", glass, front),
        ):
            found = self.bounds(bpy.data.objects[name])
            wanted = (rect.x0, rect.x1, rect.y0, rect.y1, height)
            with self.subTest(part=name):
                for actual, expected in zip(
                    (*found[0], *found[1], found[2][1]), wanted, strict=True
                ):
                    self.assertAlmostEqual(actual, expected, places=3)
