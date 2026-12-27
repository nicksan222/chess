"""The checks of seated and of moving parts notice every way two solids can meet."""

from __future__ import annotations

import sys
import unittest
from typing import TYPE_CHECKING

from shared.dimensions import Circle, Rect, Shape
from shared.dimensions.shapes import Span

if TYPE_CHECKING:
    import bpy

BLOCK = Rect(0.0, 10.0, 0.0, 10.0)
HEIGHT: Span = (0.0, 10.0)


class SolidsTestCase(unittest.TestCase):
    """Makes prisms that are gone after the test."""

    def setUp(self) -> None:
        import bpy

        from cad.harness.base.blender import modeling

        self.collection = modeling.new_collection("Native_Fit_Checks")
        self.addCleanup(bpy.data.collections.remove, self.collection)
        self.addCleanup(self._remove_objects)

    def _remove_objects(self) -> None:
        import bpy

        for obj in list(self.collection.objects):
            bpy.data.objects.remove(obj, do_unlink=True)

    def solid(
        self, name: str, shape: Shape, z_mm: Span, *, owner: str = ""
    ) -> bpy.types.Object:
        import bpy

        from cad.harness.base.blender import modeling

        part = modeling.upright_solid(
            name, modeling.Prism(shape, z_mm), self.collection
        )
        part["physical_reference"] = owner or name
        bpy.context.view_layer.update()
        return part


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class SeatedFitTest(SolidsTestCase):
    def overlaps(self, *parts: bpy.types.Object) -> dict[tuple[str, str], float]:
        from cad.harness.base.blender.fit import seated_fit

        return {
            (overlap.first, overlap.second): overlap.volume_mm3
            for overlap in seated_fit(parts).collisions
        }

    def test_parts_that_only_touch_do_not_share_space(self) -> None:
        block = self.solid("Block", BLOCK, HEIGHT)
        beside = self.solid("Beside", Rect(10.0, 20.0, 0.0, 10.0), HEIGHT)
        on_top = self.solid("On_Top", BLOCK, (10.0, 12.0))
        self.assertEqual(self.overlaps(block, beside, on_top), {})

    def test_the_shared_space_is_measured(self) -> None:
        block = self.solid("Block", BLOCK, HEIGHT)
        for name, shape, z_mm, volume in (
            ("Edge", Rect(9.99, 20.0, 0.0, 10.0), HEIGHT, 1.0),
            ("Inside", Rect(4.0, 5.0, 4.0, 5.0), (4.0, 5.0), 1.0),
            ("Around", Rect(-1.0, 11.0, -1.0, 11.0), (-1.0, 11.0), 1000.0),
            ("Same", BLOCK, HEIGHT, 1000.0),
        ):
            with self.subTest(name=name):
                other = self.solid(name, shape, z_mm)
                ((pair, shared),) = self.overlaps(block, other).items()
                self.assertEqual(set(pair), {"Block", name})
                self.assertAlmostEqual(shared, volume, delta=0.01 * volume)

    def test_a_part_in_a_hole_is_clear_until_it_meets_the_wall(self) -> None:
        import bpy

        from cad.harness.base.blender import modeling

        block = self.solid("Block", BLOCK, HEIGHT)
        hole = modeling.Prism(Circle(5.0, 5.0, 2.0), (-1.0, 11.0))
        modeling.cut_prisms(block, (hole,), "Hole", self.collection)
        pin = self.solid("Pin", Circle(5.0, 5.0, 1.5), (-5.0, 15.0))
        self.assertEqual(self.overlaps(block, pin), {})
        pin.location.x += 1.0
        bpy.context.view_layer.update()
        self.assertIn(
            "Pin", {name for pair in self.overlaps(block, pin) for name in pair}
        )

    def test_only_a_joint_that_is_declared_may_overlap(self) -> None:
        block = self.solid("Block", BLOCK, HEIGHT)
        part = self.solid("Part", BLOCK, HEIGHT, owner="Product")
        self.assertEqual(len(self.overlaps(block, part)), 1)
        for name, allowed, refused in (
            ("fit_mates", ["Block"], ["Other"]),
            ("fit_check", False, True),
            ("physical_reference", "Block", "Product"),
        ):
            with self.subTest(allowed_by=name):
                part[name] = allowed
                self.assertEqual(self.overlaps(block, part), {})
                part[name] = refused
                self.assertEqual(len(self.overlaps(block, part)), 1)


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class MotionTest(SolidsTestCase):
    """A peg above a hole in a plate."""

    def setUp(self) -> None:
        super().setUp()
        from cad.harness.base.blender import modeling

        self.plate = self.solid("Plate", BLOCK, (0.0, 1.0))
        hole = modeling.Prism(Circle(5.0, 5.0, 2.0), (-1.0, 2.0))
        modeling.cut_prisms(self.plate, (hole,), "Hole", self.collection)

    def obstacles(
        self, part: bpy.types.Object, way: tuple[tuple[float, float, float], ...]
    ) -> list[tuple[str, str]]:
        from cad.harness.base.blender.motion import contacts

        return [(c.moving, c.fixed) for c in contacts((part,), (self.plate,), way)]

    def test_a_peg_goes_through_its_hole_and_a_wide_one_does_not(self) -> None:
        above = ((0.0, 0.0, 20.0),)
        peg = self.solid("Peg", Circle(5.0, 5.0, 1.5), (-3.0, 1.0))
        self.assertEqual(self.obstacles(peg, above), [])
        wide = self.solid("Wide", Circle(5.0, 5.0, 2.5), (-3.0, 1.0))
        self.assertEqual(self.obstacles(wide, above), [("Wide", "Plate")])

    def test_a_part_that_fits_its_seat_can_still_be_unable_to_get_there(self) -> None:
        """A disc under the plate cannot come from above, only from below."""
        disc = self.solid("Disc", Circle(5.0, 5.0, 3.0), (-1.0, 0.0))
        self.assertEqual(self.obstacles(disc, ((0.0, 0.0, 20.0),)), [("Disc", "Plate")])
        self.assertEqual(self.obstacles(disc, ((0.0, 0.0, -20.0),)), [])

    def test_a_part_thinner_than_a_step_is_still_met(self) -> None:
        film = self.solid("Film", Circle(5.0, 5.0, 3.0), (-1.2, -1.0))
        self.assertEqual(self.obstacles(film, ((0.0, 0.0, 20.0),)), [("Film", "Plate")])

    def test_a_joined_part_may_enter_its_mate(self) -> None:
        plug = self.solid("Plug", Circle(5.0, 5.0, 3.0), (-1.0, 0.0))
        plug["fit_mates"] = ["Plate"]
        self.assertEqual(self.obstacles(plug, ((0.0, 0.0, 20.0),)), [])


if __name__ == "__main__":
    unittest.main()
