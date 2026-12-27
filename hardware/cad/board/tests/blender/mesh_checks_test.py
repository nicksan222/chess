"""The harness builds exact solids and refuses a part that is open, inverted or in pieces."""

import sys
import unittest
from collections.abc import Iterable
from typing import TYPE_CHECKING, cast

from cad.board.tests.blender.sections import Axis, Section
from shared import dimensions as shared
from shared.dimensions import Circle, Rect

if TYPE_CHECKING:
    import bpy

BLOCK = Rect(-10.0, 10.0, -5.0, 5.0)


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class MeshChecksTest(unittest.TestCase):
    def setUp(self) -> None:
        import bpy

        from cad.harness.base.blender import modeling

        self.collection = modeling.new_collection("Native_Mesh_Checks")
        self.block = modeling.upright_solid(
            "Block", modeling.Prism(BLOCK, (2.0, 6.0)), self.collection
        )
        self.addCleanup(bpy.data.collections.remove, self.collection)
        self.addCleanup(self._remove_objects)

    def _remove_objects(self) -> None:
        import bpy

        for obj in list(self.collection.objects):
            bpy.data.objects.remove(obj, do_unlink=True)

    def _validate(self, part: "bpy.types.Object") -> None:
        from cad.harness.base.blender import validation

        validation.validate_fdm_part(part, shared.REFERENCE_SERVICE_BUILD_VOLUME_MM)

    @staticmethod
    def _volume_mm3(part: "bpy.types.Object") -> float:
        """What the validation measured and stored on the part."""
        return cast(float, part["mesh_volume_mm3"])

    def test_a_prism_has_its_footprint_heights_and_volume(self) -> None:
        from cad.harness.base.blender import modeling, validation

        self._validate(self.block)
        self.assertEqual(
            validation.world_aabb(self.block), ((-10.0, 10.0), (-5.0, 5.0), (2.0, 6.0))
        )
        self.assertAlmostEqual(self._volume_mm3(self.block), 800.0, places=2)
        disc = modeling.upright_solid(
            "Disc", modeling.Prism(Circle(30.0, 0.0, 4.0), (0.0, 1.0)), self.collection
        )
        self._validate(disc)
        self.assertAlmostEqual(self._volume_mm3(disc), 50.27, delta=0.1)

    def test_only_the_upright_edges_are_rounded(self) -> None:
        from cad.harness.base.blender import modeling

        rounded = modeling.upright_solid(
            "Rounded", modeling.Prism(BLOCK, (0.0, 4.0), 2.0), self.collection
        )
        self._validate(rounded)
        lost_at_corners = (4.0 - 3.1416) * 2.0**2 * 4.0
        self.assertAlmostEqual(
            self._volume_mm3(rounded), 800.0 - lost_at_corners, delta=0.2
        )
        with self.assertRaisesRegex(ValueError, "radius"):
            modeling.upright_solid(
                "Folded", modeling.Prism(BLOCK, (0.0, 4.0), 5.0), self.collection
            )

    def test_overlapping_cutters_are_refused_before_the_solver_sees_them(self) -> None:
        from cad.harness.base.blender import modeling

        first = modeling.Prism(Rect(-8.0, -2.0, -1.0, 1.0), (0.0, 8.0))
        beside = modeling.Prism(Rect(-1.0, 3.0, -1.0, 1.0), (0.0, 8.0))
        crossing = modeling.Prism(Circle(-2.0, 0.0, 0.5), (0.0, 8.0))
        above = modeling.Prism(Circle(-2.0, 0.0, 0.5), (9.0, 10.0))
        with self.assertRaisesRegex(ValueError, "overlap"):
            modeling.cut_prisms(self.block, (first, crossing), "Bad", self.collection)
        modeling.cut_prisms(self.block, (first, beside, above), "Good", self.collection)
        self._validate(self.block)
        self.assertAlmostEqual(
            self._volume_mm3(self.block), 800.0 - 4.0 * (12.0 + 8.0), places=2
        )

    def test_cut_faces_take_the_colour_of_the_part(self) -> None:
        import bpy

        from cad.harness.base.blender import modeling

        colour = bpy.data.materials.new("Native_Test_Colour")
        self.addCleanup(bpy.data.materials.remove, colour)
        materials = modeling.require_object_data(self.block, bpy.types.Mesh).materials
        for x, before in ((-5.0, []), (5.0, [colour])):
            hole = modeling.Prism(Circle(x, 0.0, 1.0), (0.0, 8.0))
            modeling.cut_prisms(self.block, (hole,), "Hole", self.collection)
            with self.subTest(before=before):
                # An empty slot would take the faces and leave a later colour unused.
                self.assertEqual(list(materials), before)
                if not before:
                    materials.append(colour)
                self.assertEqual(self._colours_shown(), {colour.name})

    def _colours_shown(self) -> set[str]:
        from cad.board.tests.blender.part_probe import PartProbe

        return PartProbe(self.block).colours

    def test_rounding_at_the_end_of_a_window_is_no_fault(self) -> None:
        from cad.board.tests.blender.part_probe import PartProbe

        probe = PartProbe(self.block)
        top = 6.0
        for depth, faults in ((1e-5, set[str]()), (0.05, {"above"})):
            window = (top - depth, top + 4.0)
            open_above = Section("above", Axis.Z, (0.0, 0.0), (), window)
            with self.subTest(depth=depth):
                self.assertEqual(set(probe.faults([open_above])), faults)

    def test_a_loose_piece_is_refused(self) -> None:
        from cad.harness.base.blender import modeling

        loose = modeling.Prism(Circle(0.0, 0.0, 1.0), (7.0, 8.0))
        modeling.add_prisms(self.block, (loose,), "Loose", self.collection)
        with self.assertRaisesRegex(RuntimeError, "2 separate shells"):
            self._validate(self.block)

    def test_a_sealed_void_is_refused(self) -> None:
        from cad.harness.base.blender import modeling

        void = modeling.Prism(Circle(0.0, 0.0, 1.0), (3.0, 5.0))
        modeling.cut_prisms(self.block, (void,), "Void", self.collection)
        with self.assertRaisesRegex(RuntimeError, "2 separate shells"):
            self._validate(self.block)

    def test_an_open_mesh_is_refused(self) -> None:
        import bmesh
        import bpy

        from cad.harness.base.blender import modeling

        mesh = modeling.require_object_data(self.block, bpy.types.Mesh)
        opened = bmesh.new()
        opened.from_mesh(mesh)
        opened.faces.remove(
            next(iter(cast(Iterable[bmesh.types.BMFace], opened.faces)))
        )
        opened.to_mesh(mesh)
        opened.free()
        with self.assertRaisesRegex(RuntimeError, "not manifold"):
            self._validate(self.block)

    def test_a_solid_turned_inside_out_is_refused(self) -> None:
        import bpy

        from cad.harness.base.blender import modeling

        modeling.require_object_data(self.block, bpy.types.Mesh).flip_normals()
        with self.assertRaisesRegex(RuntimeError, "no printable volume"):
            self._validate(self.block)
