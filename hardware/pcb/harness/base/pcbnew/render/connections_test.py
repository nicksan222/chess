"""The picture of the connections shows one dot for each contact."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from pcb.harness.base.pcbnew.render.feature_board_test import feature_board


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class ConnectionsTest(unittest.TestCase):
    def test_openings_of_the_stencil_are_no_contacts(self) -> None:
        from .connections import write_connections

        circuit = feature_board()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            board = circuit.write_board(root / "sample.kicad_pcb")
            picture = write_connections(circuit, board, root / "picture.svg")
            dots = picture.read_text().count("<circle")
        # C1 and TP1 have two contacts, U1 has three, and J1 four and two bare holes. The
        # board adds two screw holes and two marks for the camera.
        self.assertEqual(dots, 2 + 2 + 3 + 4 + 2 + 2 + 2)


if __name__ == "__main__":
    unittest.main()
