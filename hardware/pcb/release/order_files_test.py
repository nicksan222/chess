"""The order files are compared with each other, and each disagreement is found."""

import unittest
from zipfile import ZipFile

from pcb.harness.base.pcbnew.render.fabrication import ORDER_NOTE
from pcb.release.order_files import order_file_findings, placed_products
from pcb.release.small_export_test import LAYERS, NAME, SmallExportCase, pack


class OrderFilesTest(SmallExportCase):
    def _findings(self) -> tuple[str, ...]:
        return tuple(order_file_findings(self.generated, NAME))

    def test_files_of_one_export_agree(self) -> None:
        self.assertEqual(self._findings(), ())

    def test_part_missing_from_one_list_is_named(self) -> None:
        for file, old, new in (
            ("assembly-bom.csv", '"R1, R2, R3",', "R1,"),
            ("positions.csv", "R2,30.0000", "R9,30.0000"),
        ):
            before = (self.generated / file).read_bytes()
            self.edit(file, old, new)
            with self.subTest(file):
                self.assertIn(f"{file}: R2 is missing", self._findings())
            (self.generated / file).write_bytes(before)

    def test_foreign_and_repeated_designators_are_rejected(self) -> None:
        """JLCPCB reads r2 as R2."""
        self.edit("positions.csv", "R1,10.0000", "r2,10.0000")
        self.edit("assembly-bom.csv", '"R1, R2, R3"', '"R1, R2, R3, TP1"')
        findings = self._findings()
        self.assertIn("positions.csv: R2 is listed twice", findings)
        self.assertIn(
            "assembly-bom.csv: TP1 is not a bought part of the board", findings
        )

    def test_wrong_lcsc_code_is_rejected(self) -> None:
        self.edit("assembly-bom.csv", "C21190", "C25804")
        self.assertIn("assembly-bom.csv: R1 is a RES_1K, not C25804", self._findings())

    def test_wrong_quantity_is_rejected(self) -> None:
        self.edit("assembly-bom.csv", "C21190,3", "C21190,2")
        self.assertEqual(
            self._findings(), ("assembly-bom.csv: C21190 counts 2, lists 3",)
        )

    def test_line_that_jlcpcb_would_cut_is_rejected(self) -> None:
        many = ", ".join(f"R{number}" for number in range(1, 202))
        self.edit("assembly-bom.csv", "R1, R2, R3", many)
        self.assertIn(
            "assembly-bom.csv: C21190 lists more than 200 parts on one line",
            self._findings(),
        )

    def test_impossible_positions_are_rejected(self) -> None:
        row = "R1,10.0000,-10.0000,Top,90.00"
        for wrong, problem in (
            ("R1,10.0000,-10.0000,top,90.00", "no valid side or rotation"),
            ("R1,10.0000,-10.0000,Top,360.00", "no valid side or rotation"),
            ("R1,10.0000,-10.0000,Top,nan", "no valid side or rotation"),
            ("R1,-10.0000,-10.0000,Top,90.00", "outside the board outline"),
            ("R1,10.0000,10.0000,Top,90.00", "outside the board outline"),
        ):
            self.edit("positions.csv", row, wrong)
            with self.subTest(wrong):
                (finding,) = self._findings()
                self.assertIn(problem, finding)
            self.edit("positions.csv", wrong, row)

    def test_archive_with_a_missing_foreign_or_changed_file_is_rejected(self) -> None:
        archive = self.generated / f"{NAME}-fabrication.zip"
        with ZipFile(archive) as content:
            files = {name: content.read(name) for name in content.namelist()}
        for name, changed, problem in (
            ("missing", {f"{NAME}-In4_Cu.gbr": None}, "In4_Cu.gbr is missing"),
            ("foreign", {"notes.txt": b""}, "notes.txt does not belong in it"),
            ("changed", {f"{NAME}-F_Cu.gbr": b"M02*"}, "F_Cu.gbr differs"),
        ):
            with ZipFile(archive, "w") as output:
                for member, data in (files | changed).items():
                    if data is not None:
                        output.writestr(member, data)
            with self.subTest(name):
                (finding,) = self._findings()
                self.assertIn(problem, finding)

    def test_order_note_must_fit_the_files(self) -> None:
        note = f"fabrication/{ORDER_NOTE}"
        for old, new, problem in (
            ("Size: 40 x 60", "Size: 40 x 61", "size is not the outline's 40 x 60 mm"),
            (f"Layers: {LAYERS}", "Layers: 8", "layer count is not the board's 6"),
            ("ENIG", "not declared", "Surface finish: not declared"),
        ):
            self.edit(note, old, new)
            pack(self.generated)
            with self.subTest(new):
                (finding,) = self._findings()
                self.assertIn(problem, finding)
            self.edit(note, new, old)

    def test_shopping_list_must_match_the_kit(self) -> None:
        self.edit("shopping-list.md", "| 34 |", "| 30 |")
        (finding,) = self._findings()
        self.assertIn("shopping-list.md: differs from the kit", finding)

    def test_outline_in_another_unit_cannot_be_judged(self) -> None:
        self.edit(f"fabrication/{NAME}-Edge_Cuts.gbr", "%MOMM*%", "%MOIN*%")
        with self.assertRaisesRegex(ValueError, "Edge_Cuts.gbr is not in millimetres"):
            self._findings()

    def test_part_list_without_parts_cannot_be_judged(self) -> None:
        header = (self.generated / "bom.csv").read_text().splitlines()[0]
        (self.generated / "bom.csv").write_text(header + "\n")
        with self.assertRaisesRegex(ValueError, "bom.csv is empty"):
            placed_products(self.generated)


if __name__ == "__main__":
    unittest.main()
