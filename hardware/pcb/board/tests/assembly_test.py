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
from pcb.harness import Circuit, MatedZone, Placement, Side
from pcb.harness.base.pcbnew.render.bom_test import (
    LEADS,
    Nets,
    definition,
    order_board,
    place,
)
from shared.dimensions import PCB_CENTER_OFFSET_Y_MM

if TYPE_CHECKING:
    from pcb.board.board import Board


def _circuit() -> Circuit[Nets]:
    """The small board of the purchase tests, with a wired header and a test pad."""
    circuit = order_board()
    header = replace(
        definition("HEADER_WITH_LEAD", LEADS),
        mated_zones=(
            MatedZone(0, 4, 5, 6),
            MatedZone(4, 9, 3, 2, role="wire_exit"),
        ),
    )
    place(circuit, "J4", header, Placement(-12, -20, 90, Side.BOTTOM))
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

    def test_pins_of_an_underside_part_are_seen_from_above(self) -> None:
        x_mm, y_mm = self.parts["J1"].pin_positions_mm["1"]
        self.assertAlmostEqual(x_mm, 10 + 1.25)
        self.assertAlmostEqual(y_mm, 0.5 + PCB_CENTER_OFFSET_Y_MM)

    def test_header_tells_where_its_plug_and_wires_go(self) -> None:
        header = self.parts["J4"]
        self.assertEqual(header.mated_zones, ((0, 4, 5, 6), (4, 9, 3, 2)))
        self.assertEqual(header.mated_zone_roles, ("housing", "wire_exit"))
        self.assertEqual(header.wire_exit_mm, (4, 2))
        self.assertIsNone(self.parts["J1"].wire_exit_mm)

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
