"""The report describes this board, and its hashes fix the files that belong together."""

import importlib.util
import json
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import cast

from pcb.harness import Circuit
from pcb.harness.base.pcbnew.layout import BoardLayout
from pcb.harness.base.pcbnew.render.bom_test import Nets, order_board
from pcb.harness.base.pcbnew.stackup import BoardIdentity
from shared.json_values import parse_json

from .report import OUTPUT_HASHES, hash_outputs, hash_tests, write_report

PASSED: dict[str, object] = {"complete": True, "planned": 1, "passed": 1}
CLEAN: dict[str, list[object]] = {
    "violations": [],
    "unconnected_items": [],
    "schematic_parity": [],
}


class OutputHashesTest(unittest.TestCase):
    def test_every_file_is_covered_except_the_list_itself(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "fabrication").mkdir()
            (root / "positions.csv").write_text("R1\r\n")
            (root / "fabrication/top.gbr").write_text("M02*\n")
            (root / OUTPUT_HASHES).write_text("old")
            before = hash_outputs(root)
            self.assertEqual(set(before), {"positions.csv", "fabrication/top.gbr"})
            (root / "fabrication/top.gbr").write_text("M02* \n")
            after = hash_outputs(root)
        self.assertEqual(before["positions.csv"], after["positions.csv"])
        self.assertNotEqual(before["fabrication/top.gbr"], after["fabrication/top.gbr"])


class TestHashesTest(unittest.TestCase):
    def test_every_file_of_the_tests_is_covered_except_compiled_ones(self) -> None:
        """A support module or a table of limits decides a result as well."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("rail_test.py", "corners/limits.csv", "__pycache__/a.pyc"):
                (root / name).parent.mkdir(exist_ok=True)
                (root / name).write_text("4.75")
            before = hash_tests(root)
            self.assertEqual(set(before), {"rail_test.py", "corners/limits.csv"})
            (root / "rail_test.py").write_text("4.9")
            self.assertNotEqual(
                hash_tests(root)["rail_test.py"], before["rail_test.py"]
            )


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class ReportTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        (self.root / "erc.json").write_text(
            json.dumps({"sheets": [{"violations": [1, 2]}, {"violations": [3]}]})
        )
        (self.root / "drc.json").write_text(json.dumps(CLEAN))

    def _manifest(
        self, circuit: Circuit[Nets], pending: tuple[str, ...] = ()
    ) -> dict[str, object]:
        write_report(circuit, self.root, "sample", pending, PASSED)
        return self._read("manifest.json")

    def _read(self, name: str) -> dict[str, object]:
        content = parse_json((self.root / name).read_text())
        return cast(dict[str, object], content)

    def test_manifest_counts_findings_and_names_the_board(self) -> None:
        circuit = order_board()
        circuit.layout = replace(
            BoardLayout(), identity=BoardIdentity("SAMPLE", "B", "2026-12-24")
        )
        manifest = self._manifest(circuit, ("Measure the supply.",))
        self.assertEqual(manifest["erc_findings"], 3)
        self.assertEqual(manifest["drc_findings"], 0)
        self.assertEqual(manifest["components"], 8)
        self.assertEqual(manifest["copper_layers"], 2)
        self.assertEqual(manifest["revision"], "B")
        self.assertEqual(manifest["remaining"], ["Measure the supply."])

    def test_board_without_an_identity_has_no_revision(self) -> None:
        self.assertIsNone(self._manifest(order_board())["revision"])

    def test_manifest_says_which_circuit_tests_ran(self) -> None:
        tests = hash_tests(Path(__file__).parent)
        checks = PASSED | {"tests": tests}
        write_report(order_board(), self.root, "sample", (), checks)
        recorded = cast(
            dict[str, object], self._read("manifest.json")["electrical_checks"]
        )
        self.assertEqual(recorded["tests"], tests)

    def test_layout_places_every_part_by_reference(self) -> None:
        self._manifest(order_board())
        layout = self._read("layout.json")
        placements = cast(dict[str, list[float]], layout["placements"])
        self.assertEqual(placements["J2"], [-5, -28.8, 0])
        components = cast(dict[str, dict[str, str]], layout["components"])
        self.assertEqual(components["J2"]["side"], "bottom")

    def test_hashes_are_written_last_and_match_the_files(self) -> None:
        self._manifest(order_board())
        written = self._read(OUTPUT_HASHES)
        self.assertEqual(written, hash_outputs(self.root))
        self.assertLessEqual(
            {"manifest.json", "layout.json", "README.md", "drc.json"}, set(written)
        )

    def test_readme_names_the_parts_whose_pins_have_no_role(self) -> None:
        """KiCad's electrical check says nothing about such a part."""
        self._manifest(order_board())
        self.assertIn(
            "without pin roles: C1, J1, J2, J3, R1, R2, R3, TP1.",
            (self.root / "README.md").read_text(),
        )

    def test_readme_does_not_claim_that_the_board_works(self) -> None:
        self._manifest(order_board())
        readme = (self.root / "README.md").read_text()
        self.assertIn("No measurement", readme)
        for drawing in ("assembly-top.pdf", "assembly-bottom.pdf"):
            self.assertIn(f"`{drawing}`", readme)
        self.assertIn("just pcb-release prototype", readme)
        self.assertNotIn("button", readme)

    def test_incomplete_electrical_checks_cannot_be_reported(self) -> None:
        with self.assertRaisesRegex(ValueError, "incomplete"):
            write_report(order_board(), self.root, "sample", (), {"complete": False})
        self.assertFalse((self.root / "manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
