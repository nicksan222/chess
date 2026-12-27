"""Every drawn solid is closed, turned outwards and as large as its outline says."""

from __future__ import annotations

import sys
import unittest
from collections.abc import Generator
from contextlib import contextmanager
from math import pi
from typing import TYPE_CHECKING

from cad.components import solids
from shared.dimensions import Rect

if TYPE_CHECKING:
    import bpy

SQUARE = ((0.0, 0.0), (4.0, 0.0), (4.0, 2.0), (0.0, 2.0))


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class SolidsTest(unittest.TestCase):
    @contextmanager
    def scratch(self) -> Generator[bpy.types.Collection]:
        """A collection that takes its objects with it."""
        import bpy

        collection = bpy.data.collections.new("Solids under test")
        bpy.context.scene.collection.children.link(collection)
        try:
            yield collection
        finally:
            for part in list(collection.objects):
                bpy.data.objects.remove(part, do_unlink=True)
            bpy.data.collections.remove(collection)

    def bounds(self, part: bpy.types.Object) -> list[tuple[float, float]]:
        import bpy

        from cad.harness.base.blender import modeling

        mesh = modeling.require_object_data(part, bpy.types.Mesh)
        points = [part.location + vertex.co for vertex in mesh.vertices]
        return [
            (min(p[axis] for p in points), max(p[axis] for p in points))
            for axis in range(3)
        ]

    def assert_bounds(
        self, part: bpy.types.Object, expected: tuple[tuple[float, float], ...]
    ) -> None:
        for found, wanted in zip(self.bounds(part), expected, strict=True):
            self.assertAlmostEqual(found[0], wanted[0], places=4)
            self.assertAlmostEqual(found[1], wanted[1], places=4)

    def volume(self, part: bpy.types.Object) -> float:
        """Signed volume of a mesh that must be closed."""
        from cad.board.tests.blender.mesh_probe import MeshParts

        parts = MeshParts(part)
        self.assertTrue(all(edge.is_manifold for edge in parts.edges), "open mesh")
        volume = parts.bm.calc_volume(signed=True)
        parts.bm.free()
        return volume

    def test_a_box_covers_its_rectangle(self) -> None:
        with self.scratch() as collection:
            part = solids.box("Box", Rect(1.0, 4.0, -2.0, 0.0), (5.0, 6.0), collection)
            self.assert_bounds(part, ((1.0, 4.0), (-2.0, 0.0), (5.0, 6.0)))
            self.assertAlmostEqual(self.volume(part), 6.0, places=4)

    def test_a_prism_runs_along_any_axis_and_either_way_round(self) -> None:
        expected = {
            "x": ((7.0, 10.0), (0.0, 4.0), (0.0, 2.0)),
            "y": ((0.0, 4.0), (7.0, 10.0), (0.0, 2.0)),
            "z": ((0.0, 4.0), (0.0, 2.0), (7.0, 10.0)),
        }
        with self.scratch() as collection:
            for outline in (SQUARE, tuple(reversed(SQUARE))):
                for axis in ("x", "y", "z"):
                    with self.subTest(axis=axis, first=outline[0]):
                        part = solids.prism(
                            "Prism", outline, (7.0, 10.0), collection, axis
                        )
                        self.assert_bounds(part, expected[axis])
                        self.assertAlmostEqual(self.volume(part), 24.0, places=3)

    def test_a_section_on_the_axis_makes_a_solid_part(self) -> None:
        with self.scratch() as collection:
            part = solids.turned(
                "Pin", ((0.0, 1.0), (2.0, 1.0), (2.0, 4.0), (0.0, 4.0)), collection
            )
            self.assert_bounds(part, ((-2.0, 2.0), (-2.0, 2.0), (1.0, 4.0)))
            self.assertAlmostEqual(self.volume(part) / (12.0 * pi), 1.0, delta=0.01)

    def test_a_section_beside_the_axis_makes_a_ring(self) -> None:
        with self.scratch() as collection:
            part = solids.turned(
                "Ring", ((1.0, 0.0), (3.0, 0.0), (3.0, 1.0), (1.0, 1.0)), collection
            )
            self.assertAlmostEqual(self.volume(part) / (8.0 * pi), 1.0, delta=0.01)

    def test_copies_share_a_mesh_and_keep_the_height_of_the_original(self) -> None:
        with self.scratch() as collection:
            pin = solids.turned(
                "Pin", ((0.0, 0.0), (1.0, 0.0), (1.0, 4.0), (0.0, 4.0)), collection
            )
            first, second = solids.copies(
                pin,
                (("Pin_1", (5.0, 0.0, 0.0)), ("Pin_2", (0.0, 9.0, 1.0))),
                collection,
            )
            self.assertEqual((first.name, second.name), ("Pin_1", "Pin_2"))
            self.assertIs(first.data, second.data)
            self.assert_bounds(first, ((4.0, 6.0), (-1.0, 1.0), (0.0, 4.0)))
            self.assert_bounds(second, ((-1.0, 1.0), (8.0, 10.0), (1.0, 5.0)))
