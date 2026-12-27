"""The snapshot that CAD reads agrees with the declared placements."""

import ast
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

from pcb.board import assembly
from pcb.board.assembly import PcbSnapshot
from pcb.components.connectors.copper_test_pad import CopperTestPad
from pcb.harness import Circuit, Placement
from pcb.harness.base.pcbnew.render.bom_test import (
    Nets,
    order_board,
)
from shared.dimensions import PCB_CENTER_OFFSET_Y_MM

if TYPE_CHECKING:
    from pcb.board.board import Board


def _circuit() -> Circuit[Nets]:
    """The small board of the purchase tests, with a test pad."""
    circuit = order_board()
    circuit.place(
        CopperTestPad,
        reference="TP2",
        placement=Placement(15, 0),
        purpose="Test pad",
        net=Nets.GROUND,
    )
    return circuit


def _snapshot() -> PcbSnapshot:
    """The small board, seen as the board that CAD expects."""
    circuit = _circuit()
    parts = {part.reference: part for part in circuit.components()}
    board = SimpleNamespace(
        components=circuit.components,
        sensors={"A1": parts["R1"]},
        leds={"A1": parts["R2"]},
        host_header=parts["J3"],
    )
    return PcbSnapshot.from_board(cast("Board", cast(object, board)))


class PcbSnapshotTest(unittest.TestCase):
    def setUp(self) -> None:
        self.snapshot = _snapshot()
        self.parts = {part.reference: part for part in self.snapshot.parts}

    def test_placements_are_given_from_the_middle_of_the_playing_area(self) -> None:
        capacitor = self.parts["C1"]
        self.assertEqual(capacitor.position_mm, (-10, PCB_CENTER_OFFSET_Y_MM))
        self.assertEqual(capacitor.rotation_degrees, 90)
        self.assertTrue(capacitor.bottom)
        self.assertFalse(self.parts["R1"].bottom)

    def test_parts_that_cad_looks_up_are_named(self) -> None:
        self.assertEqual(self.snapshot.sensors, {"A1": "R1"})
        self.assertEqual(self.snapshot.leds, {"A1": "R2"})
        self.assertEqual(self.snapshot.host_header, "J3")

    def test_bare_copper_has_no_body_to_draw(self) -> None:
        placed = {part.reference for part in _circuit().components()}
        self.assertEqual(placed - self.parts.keys(), {"TP2"})

    def test_snapshot_survives_the_file_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pcb-components.json"
            self.snapshot.write(path)
            self.assertEqual(PcbSnapshot.read(path), self.snapshot)

    def test_module_parses_in_blenders_python(self) -> None:
        source = Path(assembly.__file__).read_text()
        ast.parse(source, feature_version=(3, 11))

    def test_group_with_an_unknown_part_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown references"):
            replace(self.snapshot, leds={"A1": "D99"})
