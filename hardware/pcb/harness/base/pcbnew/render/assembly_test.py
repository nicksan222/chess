"""Assembly outputs must cover every real part with native XY/rotation intact."""

import csv
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from pcb.board.board import Board
from pcb.harness import BoardComponent, Circuit, Placement
from pcb.harness.base.pcbnew.pad import PadKind
from pcb.harness.base.pcbnew.render.feature_board_test import (
    CONNECTOR,
    TEST_PAD,
    Nets,
    Pin,
)

from .assembly import write_assembly


class AssemblyTest(unittest.TestCase):
    def test_pegs_do_not_make_a_surface_part_a_manual_one(self) -> None:
        """A bare hole is not soldered, so the machine can place the part."""
        pattern = CONNECTOR.land_pattern
        assert pattern is not None
        lands = tuple(
            pad for pad in pattern.pads if pad.kind is PadKind.SURFACE or not pad.plated
        )
        circuit = Circuit(Nets)
        circuit.place(
            BoardComponent,
            reference="J1",
            definition=replace(CONNECTOR, land_pattern=replace(pattern, pads=lands)),
            placement=Placement(0, 0),
            purpose="surface part with pegs",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "positions.csv").write_text(
                "Ref,Val,Package,PosX,PosY,Rot,Side\nJ1,native,,0,0,0,top\n"
            )
            write_assembly(circuit, root)
            with (root / "assembly-smd.csv").open() as file:
                placed = [row["Designator"] for row in csv.DictReader(file)]
        self.assertEqual(placed, ["J1"])

    def test_bare_copper_is_neither_bought_nor_placed(self) -> None:
        """Test pads are part of the board, so no assembly file may name them."""
        circuit = Circuit(Nets)
        pads = replace(TEST_PAD, bare_copper=True)
        for reference, definition in (("J1", CONNECTOR), ("TP1", pads)):
            circuit.place(
                BoardComponent,
                reference=reference,
                definition=definition,
                placement=Placement(0, 0),
                purpose="bought or bare",
                pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
            )
        header = "Ref,Val,Package,PosX,PosY,Rot,Side\n"
        connector, bare = "J1,native,,0,0,0,top\n", "TP1,native,,0,0,0,top\n"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "positions.csv").write_text(header + connector)
            write_assembly(circuit, root)
            with (root / "assembly-bom.csv").open() as file:
                bought = [row["Designators"] for row in csv.DictReader(file)]
            self.assertEqual(bought, ["J1"])
            # A machine that is told to place the pads would look for a part.
            (root / "positions.csv").write_text(header + connector + bare)
            with self.assertRaisesRegex(ValueError, "coverage"):
                write_assembly(circuit, root)

    def test_smd_and_manual_lists_partition_the_board_and_bom_totals_match(
        self,
    ) -> None:
        board = Board()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            positions = root / "positions.csv"
            with positions.open("w", newline="") as file:
                writer = csv.writer(file)
                writer.writerow(
                    ("Ref", "Val", "Package", "PosX", "PosY", "Rot", "Side")
                )
                for i, part in enumerate(board.components()):
                    writer.writerow(
                        (part.reference, "native", "", i + 0.125, -i, 90, "top")
                    )
            write_assembly(board, root)

            def rows(name: str) -> list[dict[str, str]]:
                with (root / name).open() as file:
                    return list(csv.DictReader(file))

            enriched = rows("positions.csv")
            self.assertTrue(all(row["Package"] and row["Val"] for row in enriched))
            smd, manual = rows("assembly-smd.csv"), rows("assembly-through-hole.csv")
            references = {part.reference for part in board.components()}
            self.assertEqual(
                {row["Designator"] for row in smd}
                | {row["Designator"] for row in manual},
                references,
            )
            self.assertFalse(
                {row["Designator"] for row in smd}
                & {row["Designator"] for row in manual}
            )
            self.assertEqual(
                sum(int(row["Quantity"]) for row in rows("assembly-bom.csv")),
                len(references),
            )
            self.assertIn("SW1", {row["Designator"] for row in manual})
            self.assertIn("HS1", {row["Designator"] for row in smd})
            self.assertEqual(enriched[0]["PosX"], "0.125")
            self.assertEqual(enriched[0]["Rot"], "90")
            self.assertIn("200 mm", (root / "harness.md").read_text())
            self.assertIn("180 mm", (root / "harness.md").read_text())
            self.assertIn(
                "POWER_HARNESS_HOUSING",
                {row["Product"] for row in rows("harness-bom.csv")},
            )
            harness = {
                row["Product"]: int(row["Quantity"]) for row in rows("harness-bom.csv")
            }
            for product in ("BARREL_JACK", "POWER_SWITCH", "OLED_MODULE"):
                self.assertEqual(harness[product], 1)
            positions.write_text("Ref,Val,Package,PosX,PosY,Rot,Side\n")
            with self.assertRaisesRegex(ValueError, "coverage"):
                write_assembly(board, root)
