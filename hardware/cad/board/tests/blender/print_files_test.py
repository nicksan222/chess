"""The files for the print service hold the parts of the contract, and nothing else passes."""

from __future__ import annotations

import sys
import tempfile
import unittest
from math import pi
from pathlib import Path
from typing import TYPE_CHECKING, cast
from unittest.mock import patch

from cad.components.printable.board_case import BoardCase
from cad.components.printable.hatch_cover import HatchCover
from cad.components.printable.plate_features.heights import COLOUR_CHANGE_ABOVE_BED_MM
from cad.components.printable.tile_plate import TilePlate
from cad.harness.base.component import Skin
from cad.harness.base.stl import StlSolid
from shared import dimensions as d
from shared.dimensions.shapes import Point, Span

if TYPE_CHECKING:
    import bpy

    from cad.harness.base.blender.print_files import PrintFile
    from cad.harness.base.component import PrintableComponent


# Mesh and file coordinates are single precision; this is far above their rounding.
_ROUNDING_MM = 0.002
# Places compared over each part. An odd number, so few of them lie on its middle lines.
_PLACES_ACROSS = 47


def differences(
    file: StlSolid, part: bpy.types.Object, within: Span = (0.0, d.CASE_HEIGHT_MM)
) -> list[Point]:
    """Places where a file is not as solid as the seated part between two heights.

    The part is looked at as if it lay on the bed. X and Y must be those of the assembly.
    """
    from cad.board.tests.blender.mesh_probe import MeshProbe
    from cad.harness.base.blender.validation import world_aabb

    probe = MeshProbe(part)
    (x0, x1), (y0, y1), (bed, _) = world_aabb(part)
    found: list[Point] = []
    for column in range(_PLACES_ACROSS):
        for row in range(_PLACES_ACROSS):
            x = x0 + (x1 - x0) * (column + 0.513) / _PLACES_ACROSS
            y = y0 + (y1 - y0) * (row + 0.487) / _PLACES_ACROSS
            wanted = [
                (max(bottom - bed, within[0]), min(top - bed, within[1]))
                for bottom, top in probe.section(x, y)
                if bottom - bed < within[1] - _ROUNDING_MM
                and top - bed > within[0] + _ROUNDING_MM
            ]
            written = file.solid_heights(x, y)
            if len(written) != len(wanted) or any(
                abs(a - b) > _ROUNDING_MM
                for pair in zip(written, wanted, strict=True)
                for a, b in zip(*pair, strict=True)
            ):
                found.append((x, y))
    return found


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class PrintFilesTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.output = Path(directory.name)

    def write(
        self, component: PrintableComponent, part: bpy.types.Object | None = None
    ) -> tuple[PrintFile, ...]:
        import bpy

        from cad.harness.base.blender.print_files import write_print_files

        seated = part or bpy.data.objects[component.reference]
        return write_print_files(component, seated, self.output)

    def test_each_part_lies_on_the_bed_in_its_contract_size(self) -> None:
        for component, size in (
            (BoardCase(), d.CASE_OUTER_SIZE_MM),
            (
                HatchCover(),
                (*d.CASE_HATCH_COVER_MM.size_mm, d.CASE_HATCH_COVER_THICKNESS_MM),
            ),
        ):
            with self.subTest(part=component.output_name):
                (file,) = self.write(component)
                self.assertEqual(
                    (file.name, file.shells), (f"{component.output_name}.stl", 1)
                )
                solid = StlSolid.read(self.output / file.name)
                self.assertAlmostEqual(solid.bounds_mm[0][2], 0.0, places=4)
                for found, wanted in zip(solid.size_mm, size, strict=True):
                    self.assertAlmostEqual(found, wanted, places=3)

    def test_the_plate_comes_whole_and_as_two_colours_that_fit_together(self) -> None:
        whole, dark, light = self.write(TilePlate())
        self.assertEqual(
            [file.name for file in (whole, dark, light)],
            ["tile-plate.stl", "tile-plate-dark.stl", "tile-plate-light.stl"],
        )
        self.assertEqual((whole.shells, dark.shells), (1, 1))
        self.assertAlmostEqual(
            dark.volume_mm3 + light.volume_mm3, whole.volume_mm3, delta=1.0
        )
        change = COLOUR_CHANGE_ABOVE_BED_MM
        below, above = (
            StlSolid.read(self.output / file.name).bounds_mm for file in (dark, light)
        )
        self.assertAlmostEqual(below[1][2], change, places=3)
        self.assertAlmostEqual(above[0][2], change, places=3)
        self.assertAlmostEqual(above[1][2], d.TILE_PLATE_THICKNESS_MM, places=3)

    def test_every_file_is_the_seated_part_let_down_onto_the_bed(self) -> None:
        import bpy

        change = COLOUR_CHANGE_ABOVE_BED_MM
        for component in (BoardCase(), TilePlate(), HatchCover()):
            part = bpy.data.objects[component.reference]
            for file in self.write(component):
                within = {
                    "tile-plate-dark.stl": (0.0, change),
                    "tile-plate-light.stl": (change, d.TILE_PLATE_THICKNESS_MM),
                }.get(file.name, (0.0, d.CASE_HEIGHT_MM))
                with self.subTest(file=file.name):
                    solid = StlSolid.read(self.output / file.name)
                    self.assertEqual(differences(solid, part, within), [])

    def test_a_file_that_was_moved_or_turned_is_noticed(self) -> None:
        import bpy
        from mathutils import Matrix

        from cad.board.tests.blender.mesh_probe import altered

        cover = bpy.data.objects[HatchCover().reference]
        middle = (*d.CASE_HATCH_COVER_MM.centre_mm, 0.0)
        there, back = Matrix.Translation(middle), Matrix.Translation(middle).inverted()
        for name, way in (
            ("moved", Matrix.Translation((0.5, 0.0, 0.0))),
            ("turned", there @ Matrix.Rotation(pi, 4, "Z") @ back),
        ):
            with self.subTest(way=name), altered(cover) as copy:
                copy.matrix_world = way @ cover.matrix_world
                bpy.context.view_layer.update()
                (file,) = self.write(HatchCover(), copy)
                solid = StlSolid.read(self.output / file.name)
                self.assertGreater(len(differences(solid, cover)), 5)
                self.assertEqual(differences(solid, copy), [])

    def test_the_seated_part_is_left_alone(self) -> None:
        import bpy

        cover = bpy.data.objects[HatchCover().reference]
        before = (len(bpy.data.objects), cover.matrix_world.copy())
        self.write(HatchCover())
        self.assertEqual((len(bpy.data.objects), cover.matrix_world), before)

    def test_a_part_of_another_size_is_refused(self) -> None:
        import bpy

        cover = bpy.data.objects[HatchCover().reference]
        wider = cast(bpy.types.Object, cover.copy())
        self.addCleanup(bpy.data.objects.remove, wider)
        wider.scale.x = 1.002
        bpy.context.scene.collection.objects.link(wider)
        bpy.context.view_layer.update()
        with self.assertRaisesRegex(RuntimeError, r"hatch-cover\.stl.* instead of "):
            self.write(HatchCover(), wider)

    def test_a_plate_that_is_too_thin_somewhere_is_refused(self) -> None:
        plate = TilePlate()
        assert plate.skin is not None
        thicker = Skin(plate.skin.region, plate.skin.thinnest_mm + 0.1)
        with (
            patch.object(plate, "skin", thicker),
            self.assertRaisesRegex(RuntimeError, "1.60 mm thin instead of 1.7 mm"),
        ):
            self.write(plate)


if __name__ == "__main__":
    unittest.main()
