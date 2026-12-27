"""The order files are compared with each other, and each disagreement is found."""

import unittest
from warnings import catch_warnings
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

    def test_letter_case_must_agree_with_the_board(self) -> None:
        """JLCPCB finds a part by its exact name in both files, so r1 is not R1."""
        for file, old, new in (
            ("positions.csv", "R1,10.0000", "r1,10.0000"),
            ("assembly-bom.csv", '"R1, R2, R3"', '"r1, R2, R3"'),
        ):
            self.edit(file, old, new)
            with self.subTest(file):
                self.assertEqual(
                    self._findings(),
                    (
                        f"{file}: R1 is missing",
                        f"{file}: r1 is not a bought part of the board",
                    ),
                )
            self.edit(file, new, old)

    def test_part_number_or_maker_of_another_product_is_rejected(self) -> None:
        """The assembler would see two answers to which part goes on the board."""
        for file, old, new in (
            ("assembly-bom.csv", "RC0603FR-071KL", "RC0603FR-0710KL"),
            ("assembly-bom.csv", "Yageo", "UNI-ROYAL"),
            ("positions.csv", "RC0603FR-071KL", "RC0603FR-0710KL"),
        ):
            self.edit(file, old, new)
            with self.subTest(file=file, wrong=new):
                self.assertEqual(
                    self._findings(),
                    tuple(
                        f"{file}: {name} is a RES_1K, not {new}"
                        for name in ("R1", "R2", "R3")
                    ),
                )
            self.edit(file, new, old)

    def test_wrong_lcsc_code_is_rejected(self) -> None:
        self.edit("assembly-bom.csv", "C22548", "C98220")
        self.assertIn("assembly-bom.csv: R1 is a RES_1K, not C98220", self._findings())

    def test_wrong_quantity_is_rejected(self) -> None:
        self.edit("assembly-bom.csv", "C22548,3", "C22548,2")
        self.assertEqual(
            self._findings(), ("assembly-bom.csv: C22548 counts 2, lists 3",)
        )

    def test_line_that_jlcpcb_would_cut_is_rejected(self) -> None:
        problem = "assembly-bom.csv: C22548 lists more than 200 parts on one line"
        names = [f"R{number}" for number in range(1, 202)]
        self.edit("assembly-bom.csv", "R1, R2, R3", ", ".join(names[:200]))
        self.assertNotIn(problem, self._findings())
        self.edit("assembly-bom.csv", ", R200", ", R200, R201")
        self.assertIn(problem, self._findings())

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

    def test_archive_with_two_files_of_one_name_is_rejected(self) -> None:
        """A program may unpack either of them, and only one was reviewed."""
        archive = self.generated / f"{NAME}-fabrication.zip"
        copper = f"{NAME}-F_Cu.gbr"
        with ZipFile(archive) as content:
            files = [(name, content.read(name)) for name in content.namelist()]
        with ZipFile(archive, "w") as output, catch_warnings(action="ignore"):
            for member, data in ((copper, b"M02*"), *files):
                output.writestr(member, data)
        self.assertEqual(
            self._findings(), (f"{archive.name}: {copper} is in it twice",)
        )

    def test_note_that_still_forbids_the_order_is_rejected(self) -> None:
        note = self.generated / "fabrication" / ORDER_NOTE
        note.write_text(note.read_text() + "\nDo not order yet:\n- Fit the TVS.\n")
        pack(self.generated)
        self.assertEqual(self._findings(), (f"{ORDER_NOTE}: says 'Do not order yet:'",))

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
