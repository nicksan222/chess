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
from pcb.harness import Circuit, Model3D, Placement, Side, Solid3D
from pcb.harness.base.pcbnew.render.bom_test import (
    LEADS,
    Nets,
    definition,
    order_board,
    place,
)
from shared.dimensions import PCB_CENTER_OFFSET_Y_MM, PCB_THICKNESS_MM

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


def _snapshot(circuit: Circuit[Nets]) -> PcbSnapshot:
    """The small board, seen as the board that CAD expects."""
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
        self.snapshot = _snapshot(_circuit())
        self.parts = {part.reference: part for part in self.snapshot.parts}

    def test_placements_are_given_from_the_middle_of_the_playing_area(self) -> None:
        capacitor = self.parts["C1"]
        self.assertEqual(capacitor.position_mm, (-10, PCB_CENTER_OFFSET_Y_MM))
        self.assertEqual(capacitor.rotation_degrees, 90)
        self.assertTrue(capacitor.bottom)
        self.assertFalse(self.parts["R1"].bottom)

    def test_the_drawn_space_follows_the_side_and_the_rotation(self) -> None:
        """A body of 4 x 3 x 1 mm, turned by a quarter, on top and underneath."""
        middle = PCB_CENTER_OFFSET_Y_MM
        above = (PCB_THICKNESS_MM, PCB_THICKNESS_MM + 1)
        for reference, expected in (
            ("R1", ((-11.5, -8.5), (middle + 18, middle + 22), above)),
            ("C1", ((-11.5, -8.5), (middle - 2, middle + 2), (-1, 0))),
        ):
            drawn = self.parts[reference].drawn_mm
            for span, wanted in zip(drawn, expected, strict=True):
                with self.subTest(reference=reference, wanted=wanted):
                    self.assertAlmostEqual(span[0], wanted[0])
                    self.assertAlmostEqual(span[1], wanted[1])

    def test_a_solid_beside_the_middle_is_mirrored_underneath(self) -> None:
        """Pins that stand out on one side leave on the other once the part is turned."""
        pin = Solid3D("Pin", (1, 1, 5), (6, 0, -1))
        model = Model3D((Solid3D("Can", (4, 3, 1), (0, 0, 0.5)), pin))
        circuit = order_board()
        part = replace(definition("LONG", LEADS), model_3d=model)
        place(circuit, "X1", part, Placement(0, -20, 0, Side.BOTTOM))
        (snapshot,) = (
            part for part in _snapshot(circuit).parts if part.reference == "X1"
        )
        along_x, _, along_z = snapshot.drawn_mm
        self.assertEqual(along_x, (-6.5, 2.0))
        self.assertEqual(along_z, (-1.5, 3.5))

    def test_parts_that_cad_looks_up_are_named(self) -> None:
        self.assertEqual(self.snapshot.sensors, {"A1": "R1"})
        self.assertEqual(self.snapshot.leds, {"A1": "R2"})
        self.assertEqual(self.snapshot.host_header, "J3")

    def test_every_part_of_the_model_is_listed(self) -> None:
        """The model draws test pads too, and CAD refuses a name that it cannot look up."""
        placed = {part.reference for part in _circuit().components()}
        self.assertIn("TP2", placed)
        self.assertEqual(self.parts.keys(), placed)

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
