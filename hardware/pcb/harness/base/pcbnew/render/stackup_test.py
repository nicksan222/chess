"""Check that KiCad accepts and keeps the layer stack written into a board."""

import importlib.util
import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from pcb.harness.base.pcbnew.stackup_test import six_layers


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class WriteStackupTest(unittest.TestCase):
    def test_kicad_saves_the_block_exactly_as_written(self) -> None:
        """An unchanged block proves that KiCad understood every value in it."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.stackup import stackup_block, write_stackup

        plain = six_layers()
        mask = replace(plain.layers[0], material="LPI", epsilon_r=3.8)
        coated = replace(plain, layers=(mask, *plain.layers[1:-1], mask))
        coloured = replace(coated, mask_color="Green")
        for name, stack in (
            ("plain mask", plain),
            ("described mask", coated),
            ("coloured mask", coloured),
        ):
            board = pcbnew.BOARD()
            board.SetCopperLayerCount(6)
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "board.kicad_pcb"
                pcbnew.SaveBoard(str(path), board)
                write_stackup(path, stack)
                pcbnew.SaveBoard(str(path), pcbnew.LoadBoard(str(path)))
                self.assertIn(stackup_block(stack), path.read_text())

    def test_kicad_would_choose_the_same_loss_tangents(self) -> None:
        """The value is not declared, so it must be the one KiCad assumes."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.stackup import stackup_block

        plain = six_layers()
        mask = replace(plain.layers[0], material="LPI", epsilon_r=3.8)
        block = stackup_block(replace(plain, layers=(mask, *plain.layers[1:-1], mask)))
        board = pcbnew.BOARD()
        board.SetCopperLayerCount(6)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "board.kicad_pcb"
            pcbnew.SaveBoard(str(path), board)
            silent = re.sub(r"\s*\(loss_tangent [^)]*\)", "", block)
            self.assertNotEqual(silent, block)
            path.write_text(
                path.read_text().replace("\t(setup\n", "\t(setup\n" + silent, 1)
            )
            pcbnew.SaveBoard(str(path), pcbnew.LoadBoard(str(path)))
            self.assertIn(block, path.read_text())

    def test_layers_are_named_from_top_to_bottom(self) -> None:
        from pcb.harness.base.pcbnew.render.stackup import stackup_block

        names = re.findall(r'\(layer "([^"]+)"', stackup_block(six_layers()))
        self.assertEqual(names[:4], ["F.SilkS", "F.Paste", "F.Mask", "F.Cu"])
        self.assertEqual(
            names[4:-4],
            [
                "dielectric 1",
                "In1.Cu",
                "dielectric 2",
                "In2.Cu",
                "dielectric 3",
                "In3.Cu",
                "dielectric 4",
                "In4.Cu",
                "dielectric 5",
            ],
        )
        self.assertEqual(names[-4:], ["B.Cu", "B.Mask", "B.Paste", "B.SilkS"])

    def test_file_without_one_setup_section_is_rejected(self) -> None:
        from pcb.harness.base.pcbnew.render.stackup import write_stackup

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "board.kicad_pcb"
            path.write_text("(kicad_pcb)")
            with self.assertRaisesRegex(ValueError, "setup section"):
                write_stackup(path, six_layers())


if __name__ == "__main__":
    unittest.main()
