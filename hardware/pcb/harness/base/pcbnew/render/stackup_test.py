"""Check that KiCad accepts and keeps the layer stack written into a board."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from pcb.harness.base.pcbnew.stackup_test import six_layers


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class WriteStackupTest(unittest.TestCase):
    def test_kicad_saves_the_block_exactly_as_written(self) -> None:
        """An unchanged block proves that KiCad understood every value in it."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.stackup import stackup_block, write_stackup

        board = pcbnew.BOARD()
        board.SetCopperLayerCount(6)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "board.kicad_pcb"
            pcbnew.SaveBoard(str(path), board)
            write_stackup(path, six_layers())
            pcbnew.SaveBoard(str(path), pcbnew.LoadBoard(str(path)))
            self.assertIn(stackup_block(six_layers()), path.read_text())

    def test_file_without_one_setup_section_is_rejected(self) -> None:
        from pcb.harness.base.pcbnew.render.stackup import write_stackup

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "board.kicad_pcb"
            path.write_text("(kicad_pcb)")
            with self.assertRaisesRegex(ValueError, "setup section"):
                write_stackup(path, six_layers())


if __name__ == "__main__":
    unittest.main()
