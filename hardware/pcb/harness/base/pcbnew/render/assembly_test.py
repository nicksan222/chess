"""The assembler's two files agree with the board, above all for underside parts.

KiCad counts the angle of an underside part from the part turned over, so a wrong reading
turns it around. The native test places every pad again from the finished file alone and
compares the result with the copper that KiCad saved.
"""

import csv
import importlib.util
import math
import subprocess
import tempfile
import unittest
from dataclasses import replace
from enum import StrEnum
from pathlib import Path

from pcb.harness import (
    Circuit,
    LandPattern,
    Model3D,
    Placement,
    Point,
    Side,
    Solid3D,
)
from pcb.harness.base.pcbnew.markings import PackageMarkings
from pcb.harness.base.pcbnew.render.bom_test import (
    LANDS,
    LEADS,
    Nets,
    definition,
    order_board,
    place,
)
from shared.components import (
    BOARD_COMPONENTS,
    CAP_470U,
    DISPLAY_CONNECTOR,
    EFUSE,
    RES_1K,
    SK9822,
    TCA9554,
    USB_C_RECEPTACLE,
)

from .assembly import HANDLING, write_assembly
from .bom import bought_parts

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
        self,
        native: str = NATIVE,
        circuit: Circuit[Nets] | None = None,
        print_note: str = "",
    ) -> dict[str, dict[str, str]]:
        (self.root / "positions.csv").write_text(native)
        write_assembly(circuit or order_board(), self.root, print_note)
        rows = _rows(self.root / "positions.csv")
        return {row["Designator"]: row for row in rows}

    def test_placement_file_has_the_columns_of_the_sample(self) -> None:
        self.assertEqual(
            self._write()["R1"],
            {
                "Designator": "R1",
                "Package": RES_1K.package,
                "Mid X": "9.7500",
                "Mid Y": "-10.0000",
                "Layer": "Top",
                "Rotation": "90.00",
                "Comment": RES_1K.mpn,
            },
        )

    def test_rotation_is_the_one_that_kicad_writes(self) -> None:
        """On both sides, but without a minus sign, as in the sample."""
        placed = self._write()
        expected = {
            "R1": "90.00",
            "R2": "270.00",
            "R3": "150.00",
            "C1": "90.00",
            "J1": "180.00",
            "J2": "180.00",
            "J3": "270.00",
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

    def test_bare_copper_is_in_neither_file(self) -> None:
        self.assertNotIn("TP1", self._write())
        self.assertNotIn("TP1", (self.root / "assembly-bom.csv").read_text())

    def test_bare_copper_may_be_missing_from_the_native_list(self) -> None:
        without = "".join(
            line for line in NATIVE.splitlines(True) if not line.startswith("TP1")
        )
        self.assertIn("R1", self._write(without))

    def _bom(self) -> dict[str, dict[str, str]]:
        """The rows of the parts list by part number."""
        self._write()
        rows = _rows(self.root / "assembly-bom.csv")
        return {row["*Mfg Part #"]: row for row in rows}

    def test_bom_has_the_columns_of_the_sample(self) -> None:
        """One row per product, with everything that is needed to buy and fit it."""
        rows = self._bom()
        self.assertEqual(
            rows[RES_1K.mpn],
            {
                "Item #": "3",
                "*Designator": "R1, R2, R3",
                "*Qty": "3",
                "Manufacturer": RES_1K.manufacturer,
                "*Mfg Part #": RES_1K.mpn,
                "Description / Value": RES_1K.description,
                "*Package/Footprint": RES_1K.package,
                "Type": "SMD",
                "Your Instructions / Notes": (
                    "LCSC C22548. Substitutes, ask us first: UNI-ROYAL "
                    "0603WAF1001T5E (C21190) / Panasonic ERJ-3EKF1001V (C118155) / "
                    "any 1 kohm 1 % 0603. On the underside: R3."
                ),
            },
        )
        self.assertEqual(
            [row["Item #"] for row in rows.values()], ["1", "2", "3", "4", "5"]
        )
        self.assertEqual(sum(int(row["*Qty"]) for row in rows.values()), 7)

    def test_bom_tells_surface_parts_from_parts_with_legs(self) -> None:
        """PCBWay's file requirements call a part with both Hybrid."""
        rows = self._bom()
        for spec, mounting in (
            (RES_1K, "SMD"),
            (CAP_470U, "THT"),
            (USB_C_RECEPTACLE, "Hybrid"),
        ):
            row = rows[spec.mpn]
            with self.subTest(part=spec.key):
                self.assertEqual(row["Type"], mounting)
                self.assertEqual(
                    "legs in holes: solder both" in row["Your Instructions / Notes"],
                    spec is USB_C_RECEPTACLE,
                )

    def test_bom_says_which_parts_need_care(self) -> None:
        circuit = order_board()
        place(circuit, "U1", definition(SK9822), Placement(0, 0))
        place(circuit, "U2", definition(TCA9554), Placement(5, 0))
        self._write(
            NATIVE + "U1,native,,20.0,-30.0,0.0,top\nU2,native,,25.0,-30.0,0.0,top\n",
            circuit,
        )
        notes = {
            row["*Designator"]: row["Your Instructions / Notes"]
            for row in _rows(self.root / "assembly-bom.csv")
        }
        self.assertIn("Moisture level 5a", notes["U1"])
        # A warning is no substitute, and its reason stays in the contract.
        self.assertTrue(
            notes["U2"].endswith('NXP PCA9554PW,118 (C17230). Never an "A" version.'),
            notes["U2"],
        )

    def test_stencil_notes_repeat_nothing_that_the_paste_layers_show(self) -> None:
        """Someone who reads sizes here would look for them on the wrong pads."""
        for spec in (DISPLAY_CONNECTOR, EFUSE):
            self.assertEqual(HANDLING[spec.key], "Stencil: 0.1 mm thick.")

    def test_handling_notes_belong_to_parts_of_the_board(self) -> None:
        self.assertLessEqual(set(HANDLING), {spec.key for spec in BOARD_COMPONENTS})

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

    def test_loose_parts_and_a_guide_stand_beside_the_assembly_files(self) -> None:
        self._write()
        loose = _rows(self.root / "loose-parts.csv")
        self.assertIn("THREADED_INSERT", [row["*Designator"] for row in loose])
        self.assertEqual(list(loose[0]), list(_rows(self.root / "assembly-bom.csv")[0]))
        guide = (self.root / "assembly.md").read_text()
        for name in ("assembly-bom.csv", "positions.csv", "loose-parts.csv"):
            self.assertIn(f"`{name}`", guide)
        # What to look at before all boards are soldered.
        for advice in (
            "printed dot",
            "plus sign",
            "send photos",
            "compares the marks",
            "`board-top.svg`",
            "`board-3d-top.png`",
            "`assembly-bottom.pdf`",
        ):
            self.assertIn(advice, guide)

    def test_guide_explains_marks_that_look_like_names_of_parts(self) -> None:
        note = "A1 to H8 are squares."
        self._write(print_note=note)
        self.assertIn(f"\n  {note}\n", (self.root / "assembly.md").read_text())
        self._write()
        self.assertNotIn(note, (self.root / "assembly.md").read_text())

    def test_guide_shows_the_underside_angle_on_a_part_of_the_board(self) -> None:
        """C2 has its plus leg left of its middle, by 1.25 mm, and 0.5 mm above it.

        It lies underneath, turned by 90 degrees, so KiCad writes 180 - 90. Mirrored so
        that the upper edge comes down, the leg starts at (-1.25, -0.5) and turns to
        (0.5, -1.25). The part stands at X 15, Y -20.
        """
        capacitor = replace(
            definition(CAP_470U, LEADS),
            markings=PackageMarkings(polarity=Point(-1.25, 2.1)),
        )
        circuit = Circuit(Nets, outline=order_board().outline)
        place(circuit, "C2", capacitor, Placement(-5, 10, 90, Side.BOTTOM))
        self._write(NATIVE_HEADER + "C2,native,,15.0,-20.0,90.0,bottom\n", circuit)
        guide = (self.root / "assembly.md").read_text()
        self.assertIn(
            "  Example: C2 has 90.00, and its plus leg is at X 15.50, Y -21.25.\n",
            guide,
        )
        self.assertNotIn("turned over from top to bottom", guide)

    def test_board_without_a_capacitor_underneath_has_no_example(self) -> None:
        self._write()
        self.assertNotIn("Example", (self.root / "assembly.md").read_text())

    def test_guide_says_where_a_body_lies_beside_its_pads(self) -> None:
        """The pads of LANDS have their middle at (0, 0.25) in the package drawing.

        The body of J5 lies 1.25 mm below that. A quarter turn takes it to the right as
        seen from below the board, which is the left from above. The body of U1 lies
        only 0.05 mm beside the middle of its pads.
        """
        bodies = {
            "J5": Model3D((Solid3D("Body", (4, 3, 1), (0, -1.0, 0.5)),)),
            "U1": Model3D((Solid3D("Body", (4, 3, 1), (0, 0.3, 0.5)),)),
        }
        circuit = Circuit(Nets, outline=order_board().outline)
        for reference, product, place_at in (
            ("J5", DISPLAY_CONNECTOR, Placement(0, 0, 90, Side.BOTTOM)),
            ("U1", EFUSE, Placement(0, 20)),
        ):
            part = replace(definition(product), model_3d=bodies[reference])
            place(circuit, reference, part, place_at)
        self._write(
            NATIVE_HEADER
            + "J5,native,,20.0,-30.0,90.0,bottom\nU1,native,,20.0,-10.0,0.0,top\n",
            circuit,
        )
        guide = (self.root / "assembly.md").read_text()
        self.assertIn(
            "  The middle of the body of J5 lies 1.25 mm further left than Mid.\n",
            guide,
        )
        self.assertNotIn("body of U1", guide)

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
        circuit = order_board()
        rows, copper = _placed_by_kicad(circuit)
        self.assertEqual(len(rows), 7)
        for part in bought_parts(circuit):
            pattern = part.definition.land_pattern
            assert pattern is not None
            for pad in pattern.pads:
                expected = _place(rows[part.reference], pattern, pad.center)
                actual = copper[part.reference, pad.physical_number]
                with self.subTest(part=part.reference, pad=pad.physical_number):
                    self.assertLess(math.dist(expected, actual), 0.001)


def _placed_by_kicad(
    circuit: Circuit[Nets],
) -> tuple[dict[str, dict[str, str]], dict[tuple[str, str], tuple[float, float]]]:
    """The finished rows by part, and the pads KiCad saved by part and number."""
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


def _place(
    row: dict[str, str], pattern: LandPattern[StrEnum], pad: Point
) -> tuple[float, float]:
    """Where a pad lands on the board when the part goes where its row says."""
    x_mm, y_mm = pad.x_mm - pattern.middle.x_mm, pad.y_mm - pattern.middle.y_mm
    if row["Layer"] == "Bottom":
        y_mm = -y_mm
        # A drawing in board view shows an underside part from its back.
        x_mm = -x_mm if pattern.board_top_view else x_mm
    angle = math.radians(float(row["Rotation"]))
    return (
        float(row["Mid X"]) + x_mm * math.cos(angle) - y_mm * math.sin(angle),
        float(row["Mid Y"]) + x_mm * math.sin(angle) + y_mm * math.cos(angle),
    )


if __name__ == "__main__":
    unittest.main()
