"""The parts list of the circuit board survives the way from the host into Blender."""

import ast
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from cad.board.tests.stand_in_board import stand_in_snapshot

from .pcb import PcbPart, PcbSnapshot

# A connector with every detail that the circuit board can export.
CONNECTOR = PcbPart(
    reference="X9",
    value="connector",
    body_mm=(5.0, 4.0, 3.0),
    position_mm=(1.5, -2.5),
    rotation_degrees=90.0,
    bottom=True,
    drawn_mm=((-0.5, 3.5), (-5.0, 0.0), (-3.0, 3.1)),
)


class PcbSnapshotTest(unittest.TestCase):
    def test_roundtrip_preserves_every_part_and_group(self) -> None:
        board = stand_in_snapshot()
        source = replace(board, parts=(*board.parts, CONNECTOR))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pcb.json"
            source.write(path)
            self.assertEqual(PcbSnapshot.read(path), source)

    def test_unknown_group_reference_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown references"):
            replace(stand_in_snapshot(), host_header="missing")

    def test_nonphysical_body_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "positive"):
            replace(CONNECTOR, body_mm=(0.0, 1.0, 1.0))

    def test_a_drawn_body_without_volume_is_rejected(self) -> None:
        along_x, along_y, _ = CONNECTOR.drawn_mm
        with self.assertRaisesRegex(ValueError, "low edges first"):
            replace(CONNECTOR, drawn_mm=(along_x, along_y, (0.0, 0.0)))

    def test_cad_sources_parse_in_blenders_python_311(self) -> None:
        root = Path(__file__).resolve().parents[2]
        for path in root.rglob("*.py"):
            with self.subTest(path=path.relative_to(root)):
                ast.parse(path.read_text(), filename=str(path), feature_version=(3, 11))
