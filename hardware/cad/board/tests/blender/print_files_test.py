"""The files for the print service hold the parts of the contract, and nothing else passes."""

from __future__ import annotations

import sys
import tempfile
import unittest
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

if TYPE_CHECKING:
    import bpy

    from cad.harness.base.blender.print_files import PrintFile
    from cad.harness.base.component import PrintableComponent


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
