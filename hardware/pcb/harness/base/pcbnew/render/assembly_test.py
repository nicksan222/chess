"""The assembler's two files agree with the board, above all for underside parts.

KiCad exports the angle of an underside part after its flip, and JLCPCB counts every
angle from its own drawing of the part. Either difference turns a part around. The native
test places every pad again from the exported file alone, as JLCPCB does, and compares
the result with the copper that KiCad saved.
"""

import csv
import importlib.util
import math
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from pcb.harness import Circuit, Net, Placement, Point
from pcb.harness.base.pcbnew.render.bom_test import (
    LANDS,
    LEADS,
    Nets,
    definition,
    order_board,
    place,
)
from shared.components import COMPONENTS, RES_1K, USB_C_RECEPTACLE

from .assembly import write_assembly
from .bom import bought_parts, lcsc_source

NATIVE_HEADER = "Ref,Val,Package,PosX,PosY,Rot,Side\n"
# What KiCad exports for `order_board`: 40 x 60 mm, origin at its upper left corner.
NATIVE = (
    NATIVE_HEADER
    + """\
C1,native,,10.0,-30.0,90.0,bottom
J1,native,,30.0,-30.0,180.0,bottom
J2,native,,15.0,-58.8,180.0,bottom
J3,native,,30.0,-45.0,-90.0,bottom
R1,native,,10.0,-10.0,90.0,top
R2,native,,30.0,-10.0,-90.0,top
R3,native,,20.0,-20.0,150.0,bottom
TP1,native,,20.0,-40.0,0.0,top
"""
)


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


class AssemblyTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)

    def _write(
        self, native: str = NATIVE, circuit: Circuit[Nets] | None = None
    ) -> dict[str, dict[str, str]]:
        (self.root / "positions.csv").write_text(native)
        write_assembly(circuit or order_board(), self.root)
        rows = _rows(self.root / "positions.csv")
        return {row["Designator"]: row for row in rows}

    def test_placement_file_has_the_columns_jlcpcb_reads(self) -> None:
        row = self._write()["R1"]
        self.assertEqual(
            list(row)[:5], ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]
        )
        self.assertEqual(
            (row["Mid X"], row["Mid Y"], row["Layer"], row["Rotation"]),
            ("9.7500", "-10.0000", "Top", "90.00"),
        )

    def test_rotation_is_counted_from_above_the_component(self) -> None:
        placed = self._write()
        expected = {
            "R1": "90.00",
            "R2": "270.00",
            "R3": "30.00",
            "C1": "90.00",
            # JLCPCB draws this header turned by 180 degrees.
            "J1": "180.00",
            "J2": "0.00",
            # The land pattern shows the holes from above the board, so the 90 degrees
            # that the board declares are 270 on the socket's side. JLCPCB draws the
            # socket turned by another 270.
            "J3": "180.00",
        }
        self.assertEqual(
            {reference: row["Rotation"] for reference, row in placed.items()}, expected
        )

    def test_underside_parts_keep_the_origin_of_the_board_files(self) -> None:
        """Mid X is not mirrored: Gerber files and positions share one origin."""
        row = self._write()["J3"]
        self.assertEqual(
            (row["Mid X"], row["Mid Y"], row["Layer"]),
            ("29.7500", "-45.0000", "Bottom"),
        )

    def test_position_is_the_middle_of_the_pads(self) -> None:
        """The pads lie 0.25 mm beside the origin of each land pattern, those of J2 also
        0.125 mm to its right, which is the left when seen from above the board.
        """
        placed = self._write()
        for reference, expected in (
            ("R1", ("9.7500", "-10.0000")),
            ("R2", ("30.2500", "-10.0000")),
            ("J1", ("30.0000", "-29.7500")),
            ("J2", ("14.8750", "-58.5500")),
        ):
            row = placed[reference]
            with self.subTest(part=reference):
                self.assertEqual((row["Mid X"], row["Mid Y"]), expected)

    def test_part_nobody_compared_with_the_drawing_at_jlcpcb_is_rejected(self) -> None:
        """Without a word it would be placed as if both drawings agreed."""
        unread = replace(RES_1K.sourcing.sources[0], library_turn=None)
        spec = replace(RES_1K, sourcing=replace(RES_1K.sourcing, sources=(unread,)))
        with (
            patch.dict(COMPONENTS, {RES_1K.key: spec}),
            self.assertRaisesRegex(ValueError, "R1: .*C22548.*compared"),
        ):
            self._write()

    def test_bare_copper_is_in_neither_file(self) -> None:
        self.assertNotIn("TP1", self._write())
        self.assertNotIn("TP1", (self.root / "assembly-bom.csv").read_text())

    def test_bare_copper_may_be_missing_from_the_native_list(self) -> None:
        without = "".join(
            line for line in NATIVE.splitlines(True) if not line.startswith("TP1")
        )
        self.assertIn("R1", self._write(without))

    def test_bom_groups_equal_parts_under_their_lcsc_code(self) -> None:
        self._write()
        rows = {
            row["JLCPCB Part #"]: row for row in _rows(self.root / "assembly-bom.csv")
        }
        resistor = rows["C22548"]
        self.assertEqual(resistor["Designator"], "R1, R2, R3")
        self.assertEqual(resistor["Quantity"], "3")
        self.assertEqual(resistor["Comment"], RES_1K.description)
        self.assertEqual(resistor["Footprint"], RES_1K.package)
        self.assertEqual(rows["C109066"]["Type"], "Through-hole")
        self.assertEqual(rows["C165948"]["Type"], "Hybrid")
        self.assertEqual(sum(int(row["Quantity"]) for row in rows.values()), 7)

    def test_designators_are_listed_in_reading_order(self) -> None:
        circuit = order_board()
        place(circuit, "R10", definition(RES_1K), Placement(0, 0))
        self._write(NATIVE + "R10,native,,20.0,-30.0,0.0,top\n", circuit)
        self.assertIn('"R1, R2, R3, R10"', (self.root / "assembly-bom.csv").read_text())

    def test_pegs_do_not_make_a_surface_part_a_manual_one(self) -> None:
        """A bare hole is not soldered, so the machine can place the part."""
        peg = replace(
            LEADS[1], number="PEG", width_mm=1, height_mm=1, drill_mm=1, plated=False
        )
        circuit = Circuit(Nets, outline=order_board().outline)
        place(
            circuit,
            "J2",
            definition(USB_C_RECEPTACLE, (*LANDS, peg)),
            Placement(0, 0),
        )
        self._write(NATIVE_HEADER + "J2,native,,20.0,-30.0,0.0,top\n", circuit)
        self.assertEqual(_rows(self.root / "assembly-bom.csv")[0]["Type"], "SMD")

    def test_shopping_list_stands_beside_the_assembly_files(self) -> None:
        self._write()
        self.assertIn("THREADED_INSERT", (self.root / "shopping-list.md").read_text())
        note = (self.root / "assembly.md").read_text()
        for name in ("assembly-bom.csv", "positions.csv", "shopping-list.md"):
            self.assertIn(f"`{name}`", note)
        # What to look at before an order, and what to do about a part that lies wrong.
        self.assertIn("placement preview", note)
        self.assertIn("`docs/fabrication.md`", note)
        self.assertIn("`library_turn`", note)
        self.assertIn("ask JLCPCB", note)

    def test_missing_unknown_and_repeated_parts_are_rejected(self) -> None:
        for name, native in (
            ("missing", NATIVE.replace("C1,native,,10.0,-30.0,90.0,bottom\n", "")),
            ("unknown", NATIVE + "U9,native,,1.0,-1.0,0.0,top\n"),
            ("repeated", NATIVE + "R1,native,,10.0,-10.0,90.0,top\n"),
            ("empty", NATIVE_HEADER),
        ):
            with self.subTest(name), self.assertRaisesRegex(ValueError, "coverage"):
                self._write(native)

    def test_native_row_that_contradicts_the_board_is_rejected(self) -> None:
        """Another export option would move or turn every underside part."""
        row = "C1,native,,10.0,-30.0,90.0,bottom"
        for name, wrong in (
            ("mirrored X", "C1,native,,-10.0,-30.0,90.0,bottom"),
            ("other origin", "C1,native,,10.0,30.0,90.0,bottom"),
            ("other angle", "C1,native,,10.0,-30.0,270.0,bottom"),
            ("other side", "C1,native,,10.0,-30.0,90.0,top"),
            ("slightly moved", "C1,native,,10.02,-30.0,90.0,bottom"),
            ("slightly turned", "C1,native,,10.0,-30.0,90.02,bottom"),
            ("not a number", "C1,native,,10.0,-30.0,nan,bottom"),
        ):
            with self.subTest(name), self.assertRaisesRegex(ValueError, "C1.*board"):
                self._write(NATIVE.replace(row, wrong))


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class NativePlacementTest(unittest.TestCase):
    def test_exported_file_puts_every_pad_on_its_copper(self) -> None:
        """Read as JLCPCB reads it, the file reproduces the board KiCad saved."""
        circuit = order_board()
        rows, copper = placed_by_kicad(circuit)
        self.assertEqual(len(rows), 7)
        parts = {part.reference: part for part in bought_parts(circuit)}
        for reference, row in rows.items():
            definition = parts[reference].definition
            pattern = definition.land_pattern
            assert pattern is not None
            turn = lcsc_source(COMPONENTS[definition.product.key]).library_turn
            assert turn is not None
            for pad in pattern.pads:
                # A drawing in board view shows an underside part from its back.
                mirrored = -1 if pattern.board_top_view else 1
                seen = Point(
                    mirrored * (pad.center.x_mm - pattern.middle.x_mm),
                    pad.center.y_mm - pattern.middle.y_mm,
                )
                expected = as_jlcpcb_places(row, _turned(seen, -turn.degrees))
                actual = copper[reference, pad.physical_number]
                with self.subTest(part=reference, pad=pad.physical_number):
                    self.assertLess(math.dist(expected, actual), 0.001)


def placed_by_kicad[BoardNet: Net](
    circuit: Circuit[BoardNet],
) -> tuple[dict[str, dict[str, str]], dict[tuple[str, str], tuple[float, float]]]:
    """The rows for JLCPCB by part, and the pads KiCad saved by part and number."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        board = root / "sample.kicad_pcb"
        circuit.write_board(board)
        subprocess.run(
            ("kicad-cli", "pcb", "export", "pos", "--format", "csv")
            + ("--units", "mm", "-o", str(root / "positions.csv"), str(board)),
            check=True,
            capture_output=True,
            timeout=60,
        )
        write_assembly(circuit, root)
        rows = {row["Designator"]: row for row in _rows(root / "positions.csv")}
        return rows, _native_pads(board)


def _native_pads(path: Path) -> dict[tuple[str, str], tuple[float, float]]:
    """Pad centres of a saved board by part and pad number, with Y upwards."""
    import pcbnew

    return {
        (footprint.GetReference(), pad.GetNumber()): (
            pcbnew.ToMM(pad.GetPosition().x),
            -pcbnew.ToMM(pad.GetPosition().y),
        )
        for footprint in pcbnew.LoadBoard(str(path)).GetFootprints()
        for pad in footprint.Pads()
    }


def as_jlcpcb_places(row: dict[str, str], pad: Point) -> tuple[float, float]:
    """Where a pad of JLCPCB's own drawing lands on the board, seen from above it."""
    turned = _turned(pad, float(row["Rotation"]))
    mirrored = -1 if row["Layer"] == "Bottom" else 1
    return (
        float(row["Mid X"]) + mirrored * turned.x_mm,
        float(row["Mid Y"]) + turned.y_mm,
    )


def _turned(point: Point, degrees: float) -> Point:
    """Turn a point counterclockwise in the component's own view."""
    cosine, sine = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return Point(
        point.x_mm * cosine - point.y_mm * sine,
        point.x_mm * sine + point.y_mm * cosine,
    )


if __name__ == "__main__":
    unittest.main()
