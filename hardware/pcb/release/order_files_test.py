"""The order files are compared with each other, and each disagreement is found."""

import re
import unittest
from warnings import catch_warnings
from zipfile import ZipFile

from pcb.harness.base.pcbnew.render.fabrication import ORDER_NOTE
from pcb.release.order_files import order_file_findings, placed_products
from pcb.release.small_export_test import NAME, SmallExportCase, pack

_BOM, _POSITIONS = "assembly-bom.csv", "positions.csv"


class OrderFilesTest(SmallExportCase):
    def _findings(self) -> tuple[str, ...]:
        return tuple(order_file_findings(self.generated, NAME))

    def test_files_of_one_export_agree(self) -> None:
        self.assertEqual(self._findings(), ())

    def test_part_missing_from_one_list_is_named(self) -> None:
        for file, old, new in (
            ("assembly-bom.csv", '"R1, R2, R3",', "R1,"),
            ("positions.csv", "R2,", "R9,"),
        ):
            before = (self.generated / file).read_bytes()
            self.edit(file, old, new)
            with self.subTest(file):
                self.assertIn(f"{file}: R2 is missing", self._findings())
            (self.generated / file).write_bytes(before)

    def test_foreign_and_repeated_designators_are_rejected(self) -> None:
        """A machine that turns names into capitals reads r2 as R2."""
        self.edit("positions.csv", "R1,", "r2,")
        self.edit("assembly-bom.csv", '"R1, R2, R3"', '"R1, R2, R3, TP1"')
        findings = self._findings()
        self.assertIn("positions.csv: R2 is listed twice", findings)
        self.assertIn(
            "assembly-bom.csv: TP1 is not a bought part of the board", findings
        )

    def test_letter_case_must_agree_with_the_board(self) -> None:
        """A machine that compares the exact names of both files does not find r1."""
        for file, old, new in (
            ("positions.csv", "R1,", "r1,"),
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

    def test_every_mistake_about_a_part_is_rejected(self) -> None:
        """The buyer and the assembler read these words, and nobody asks us about them."""
        for file, name, column, right, wrong in (
            (_BOM, "R1", "*Mfg Part #", "RC0603FR-071KL", "RC0603FR-0710KL"),
            (_BOM, "R1", "Manufacturer", "Yageo", "UNI-ROYAL"),
            (_BOM, "R1", "*Package/Footprint", "0603 (1608 metric)", "0402"),
            (_BOM, "R1", "Description / Value", "1 kohm 1 %", "130 kohm 5 %"),
            (_BOM, "J1", "Type", "THT", "SMD"),
            (_BOM, "J2", "Type", "Hybrid", "THT"),
            (_BOM, "R1", "Type", "SMD", "THT"),
            (_POSITIONS, "R1", "Comment", "RC0603FR-071KL", "RC0603FR-0710KL"),
            (_POSITIONS, "R1", "Package", "0603 (1608 metric)", "1206"),
        ):
            with self.subTest(file=file, name=name, wrong=wrong):
                rejected = self._after_edit(file, name, right, wrong)
                self.assertRegex(
                    rejected[0], rf"^{file}: {name} has {re.escape(column)} "
                )
                self.assertIn(wrong, rejected[0])

    def test_every_mistake_in_the_notes_is_rejected(self) -> None:
        for name, right, wrong, missing in (
            ("R1", "LCSC C22548", "LCSC C98220", "LCSC C22548"),
            ("R1", "0603WAF1001T5E", "0603WAF1002T5E", "UNI-ROYAL 0603WAF1001T5E"),
            ("R1", ", ask us first:", ":", "Substitutes, ask us first: "),
            ("U1", ' Never an ""A"" version.', "", 'Never an "A" version'),
            ("U1", 'Never an ""A"" version', "TCA9554APWR", 'Never an "A" version'),
            ("U2", "Moisture level 5a: ", "", "Moisture level 5a: solder within 24"),
            ("J2", ": solder both", "", "legs in holes: solder both"),
        ):
            with self.subTest(name=name, wrong=wrong):
                (rejected, *_) = self._after_edit(_BOM, name, right, wrong)
                self.assertIn(f"{_BOM}: {name}: the notes do not say", rejected)
                self.assertIn(missing, rejected)

    def test_wrong_words_about_the_underside_are_rejected(self) -> None:
        for name, right, wrong in (
            ("J1", " On the underside.", ""),
            ("R1", " On the underside: R3.", ""),
            ("R1", " On the underside: R3.", " On the underside: R2."),
            ("R1", " On the underside: R3.", " On the underside."),
            ("U1", "LCSC", "On the underside. LCSC"),
        ):
            with self.subTest(name=name, wrong=wrong):
                (rejected,) = self._after_edit(_BOM, name, right, wrong)
                self.assertRegex(rejected, rf"^{_BOM}: the notes of .* say '.*', not '")

    def _after_edit(
        self, file: str, name: str, right: str, wrong: str
    ) -> tuple[str, ...]:
        """What the check says while the line of one part is wrong."""
        path = self.generated / file
        before = path.read_text()
        (line,) = (
            line for line in before.splitlines() if re.search(rf"\b{name}\b", line[:20])
        )
        self.assertIn(right, line)
        path.write_text(before.replace(line, line.replace(right, wrong)))
        findings = self._findings()
        path.write_text(before)
        return findings

    def test_wrong_quantity_is_rejected(self) -> None:
        self.edit("assembly-bom.csv", '"R1, R2, R3",3', '"R1, R2, R3",2')
        self.assertEqual(
            self._findings(), ("assembly-bom.csv: RC0603FR-071KL counts 2, lists 3",)
        )

    def test_impossible_positions_are_rejected(self) -> None:
        row = "9.7500,-10.0000,Top,90.00"
        for wrong, problem in (
            ("9.7500,-10.0000,top,90.00", "no valid side or rotation"),
            ("9.7500,-10.0000,Top,360.00", "no valid side or rotation"),
            ("9.7500,-10.0000,Top,nan", "no valid side or rotation"),
            ("-9.7500,-10.0000,Top,90.00", "outside the board outline"),
            ("9.7500,10.0000,Top,90.00", "outside the board outline"),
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

    def test_note_with_an_open_question_is_rejected(self) -> None:
        self.edit(f"fabrication/{ORDER_NOTE}", "ENIG", "not declared")
        pack(self.generated)
        self.assertEqual(
            self._findings(), (f"{ORDER_NOTE}: says 'Surface finish: not declared'",)
        )

    def test_a_part_that_needs_no_question_must_say_so(self) -> None:
        self.edit("loose-parts.csv", "Needs no question: Kingston", "Kingston")
        self.assertIn(
            "loose-parts.csv: MICRO_SD: the notes do not say 'Needs no question: '",
            self._findings(),
        )

    def test_loose_parts_must_match_the_kit(self) -> None:
        self.edit("loose-parts.csv", "THREADED_INSERT,38,", "THREADED_INSERT,30,")
        (finding,) = self._findings()
        self.assertIn("loose-parts.csv: differs from the kit", finding)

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
