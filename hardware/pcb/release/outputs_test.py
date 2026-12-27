"""Each question about the generated files is shown to reject a broken export."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from pcb.harness.base.pcbnew.render.report import hash_tests
from pcb.harness.checks.pcbnew.reports import ErcAllowance
from pcb.release.outputs import (
    board_check_findings,
    declared_work_findings,
    electrical_rule_findings,
    freshness_findings,
    printed_part_findings,
    rule_check_findings,
    uncommitted_files,
)
from pcb.release.reading import read_object
from pcb.release.small_export_test import (
    DIGEST,
    PRINT_FILE,
    SmallExportCase,
    write_json,
)


class FreshnessTest(SmallExportCase):
    def _findings(self, digest: str = DIGEST) -> tuple[str, ...]:
        return tuple(freshness_findings(self.generated, digest))

    def test_untouched_export_of_this_source_is_fresh(self) -> None:
        self.assertEqual(self._findings(), ())

    def test_export_of_an_older_source_is_rejected(self) -> None:
        (finding,) = self._findings("fedcba9876543210")
        self.assertEqual(
            finding,
            "generated from source 0123456789ab, but the source is now fedcba987654",
        )

    def test_edited_added_and_removed_files_are_named(self) -> None:
        self.edit("positions.csv", "Bottom", "Top")
        (self.generated / "assembly-smd.csv").touch()
        (self.generated / "assembly.md").unlink()
        self.assertEqual(
            [finding.partition(":")[0] for finding in self._findings()],
            ["assembly-smd.csv", "assembly.md", "positions.csv"],
        )

    def test_window_state_of_kicad_is_not_part_of_the_export(self) -> None:
        (self.generated / "sample.kicad_prl").touch()
        self.assertEqual(self._findings(), ())


class UncommittedFilesTest(unittest.TestCase):
    def test_changed_and_new_files_are_listed_until_committed(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repository = Path(directory)

            def git(*arguments: str) -> None:
                identity = ("-c", "user.name=test", "-c", "user.email=test@example.com")
                subprocess.run(
                    ("git", *identity, *arguments), cwd=repository, check=True
                )

            git("init", "--quiet")
            (repository / "pcb").mkdir()
            (repository / "pcb/board.py").write_text("one")
            (repository / "notes.md").write_text("elsewhere")
            git("config", "status.showUntrackedFiles", "no")  # Hides new files.
            self.assertEqual(uncommitted_files(repository, ("pcb",)), ("pcb/board.py",))
            git("add", "pcb")
            git("commit", "--quiet", "--message", "first")
            self.assertEqual(uncommitted_files(repository, ("pcb",)), ())
            (repository / "pcb/board.py").write_text("two")
            self.assertEqual(uncommitted_files(repository, ("pcb",)), ("pcb/board.py",))

    def test_folder_that_git_cannot_read_does_not_count_as_committed(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaises(subprocess.CalledProcessError),
        ):
            uncommitted_files(Path(directory), (".",))


class RuleCheckTest(SmallExportCase):
    def test_clean_report_is_accepted(self) -> None:
        self.assertEqual(tuple(rule_check_findings(self.generated)), ())

    def test_violations_open_connections_and_parity_faults_are_rejected(self) -> None:
        for key in ("violations", "unconnected_items", "schematic_parity"):
            report: dict[str, list[object]] = {
                "violations": [],
                "unconnected_items": [],
                "schematic_parity": [],
            }
            report[key] = [{"type": "fault"}]
            write_json(self.generated / "drc.json", report)
            with self.subTest(key):
                (finding,) = rule_check_findings(self.generated)
                self.assertIn("KiCad reports 1", finding)


class ElectricalRuleTest(SmallExportCase):
    ALLOWANCE = ErcAllowance("missing_unit", "The spare gate is tied off.")

    def _write(self, rule: str) -> None:
        violation = {"type": rule, "description": "text", "items": list[object]()}
        write_json(
            self.generated / "erc.json",
            {"sheets": [{"path": "/", "violations": [violation]}]},
        )

    def test_report_without_findings_is_accepted(self) -> None:
        self.assertEqual(tuple(electrical_rule_findings(self.generated, ())), ())

    def test_report_that_covers_no_sheet_is_rejected(self) -> None:
        """KiCad names at least the first page, so an empty list judged nothing."""
        write_json(self.generated / "erc.json", {"sheets": []})
        self.assertEqual(
            tuple(electrical_rule_findings(self.generated, ())),
            ("KiCad's electrical report covers no sheet",),
        )

    def test_explained_finding_is_accepted_and_another_one_is_not(self) -> None:
        self._write("missing_unit")
        allowed = (self.ALLOWANCE,)
        self.assertEqual(tuple(electrical_rule_findings(self.generated, allowed)), ())
        self._write("pin_not_driven")
        (finding,) = electrical_rule_findings(self.generated, allowed)
        self.assertIn("pin_not_driven", finding)

    def test_report_that_nobody_judged_is_rejected_even_when_empty(self) -> None:
        (finding,) = electrical_rule_findings(self.generated, None)
        self.assertEqual(
            finding, "nobody has judged the 0 findings of KiCad's electrical check"
        )


class BoardCheckTest(SmallExportCase):
    def _findings(self) -> tuple[str, ...]:
        return tuple(board_check_findings(self.generated, self.case.tests))

    def _write(self, *, complete: bool, cases: dict[str, dict[str, str]]) -> None:
        write_json(
            self.generated / "electrical-checks/results.json",
            {"complete": complete, "cases": cases},
        )

    def test_recorded_passes_of_every_test_are_accepted(self) -> None:
        self.assertEqual(self._findings(), ())

    def test_failed_or_blocked_case_is_rejected(self) -> None:
        for status in ("failed", "blocked"):
            self._write(
                complete=True, cases={"tests.rail_test.test_drop": {"status": status}}
            )
            with self.subTest(status):
                self.assertEqual(
                    self._findings(), (f"tests.rail_test.test_drop: {status}",)
                )

    def test_incomplete_and_empty_runs_are_rejected(self) -> None:
        passed = {"tests.rail_test.test_drop": {"status": "passed"}}
        self._write(complete=False, cases=passed)
        self.assertEqual(self._findings(), ("the recorded run is incomplete",))
        self._write(complete=True, cases={})
        self.assertIn("the recorded run is incomplete", self._findings())

    def _record_tests(self, tests: dict[str, str] | None) -> None:
        path = self.generated / "manifest.json"
        checks = {} if tests is None else {"tests": tests}
        write_json(path, read_object(path) | {"electrical_checks": checks})

    def test_test_without_a_recorded_result_is_named(self) -> None:
        for name in ("eeprom_test.py", "test_fuse.py"):
            path = self.case.tests / name
            path.touch()
            self._record_tests(hash_tests(self.case.tests))
            with self.subTest(name):
                self.assertEqual(self._findings(), (f"{name}: no recorded result",))
            path.unlink()

    def test_support_module_of_the_tests_needs_no_result(self) -> None:
        (self.case.tests / "support.py").touch()
        self._record_tests(hash_tests(self.case.tests))
        self.assertEqual(self._findings(), ())

    def test_test_that_changed_after_the_run_is_named(self) -> None:
        """Tests are not part of the source digest, so freshness would miss it."""
        path = self.case.tests / "rail_test.py"
        path.write_text("LIMIT_V = 4.9")
        changed = ("rail_test.py: changed since the recorded run",)
        self.assertEqual(self._findings(), changed)
        path.unlink()
        self.assertEqual(self._findings(), changed)

    def test_export_that_does_not_name_its_tests_is_rejected(self) -> None:
        self._record_tests(None)
        self.assertEqual(
            self._findings(), ("the export does not say which circuit tests it ran",)
        )


class PrintedPartsTest(SmallExportCase):
    def setUp(self) -> None:
        super().setUp()
        self.printed = self.case.printed_parts

    def _assert_rejected(self) -> None:
        (finding,) = printed_part_findings(self.printed)
        self.assertIn("print files", finding)

    def test_files_of_this_source_are_accepted(self) -> None:
        self.assertEqual(tuple(printed_part_findings(self.printed)), ())

    def test_missing_and_changed_print_files_are_rejected(self) -> None:
        (self.printed / PRINT_FILE).write_text("solid other\nendsolid other\n")
        self._assert_rejected()
        (self.printed / PRINT_FILE).unlink()
        self._assert_rejected()

    def test_files_of_an_older_source_are_rejected(self) -> None:
        path = self.printed / "manifest.json"
        write_json(path, read_object(path) | {"source_digest": "older"})
        self._assert_rejected()

    def test_files_made_around_another_circuit_board_are_rejected(self) -> None:
        fingerprints = ("source_digest", "pcb_sha256", "glb_sha256", "snapshot_sha256")
        board = dict.fromkeys(fingerprints, "other")
        write_json(self.printed / "3d-models.json", board)
        path = self.printed / "manifest.json"
        write_json(path, read_object(path) | {"pcb_provenance": board})
        self._assert_rejected()


class DeclaredWorkTest(SmallExportCase):
    def test_open_work_of_the_board_is_repeated(self) -> None:
        self.assertEqual(tuple(declared_work_findings(self.generated)), ())
        self.edit("manifest.json", '"remaining": []', '"remaining": ["Fit the TVS."]')
        self.assertEqual(
            tuple(declared_work_findings(self.generated)), ("Fit the TVS.",)
        )


if __name__ == "__main__":
    unittest.main()
