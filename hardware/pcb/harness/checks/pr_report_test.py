"""Check what the pull-request report reads from a native board."""

import importlib.util
import tempfile
import unittest
from pathlib import Path

from pcb.harness.base.pcbnew.render.feature_board_test import LAYOUT, feature_board

from .pr_report import board_snapshot


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class BoardSnapshotTest(unittest.TestCase):
    def test_areas_without_copper_are_not_reported_as_copper(self) -> None:
        """KiCad stores them as zones too, but they hold no net and no copper."""
        from pcb.harness.base.pcbnew.render.board import write_board

        with tempfile.TemporaryDirectory() as directory:
            path = write_board(feature_board(), Path(directory) / "board.kicad_pcb")
            snapshot = board_snapshot(path)
        self.assertEqual(len(snapshot.zones), len(LAYOUT.planes))
        self.assertEqual({zone.net_name for zone in snapshot.zones}, {"+5V", "GND"})


if __name__ == "__main__":
    unittest.main()
