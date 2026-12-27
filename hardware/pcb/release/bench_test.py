"""Bench records are read strictly, and no code path writes one."""

import ast
import json
import tempfile
import unittest
from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

from pcb.release.bench import (
    BEFORE_ORDER,
    ON_PROTOTYPE,
    assumption_findings,
    bench_findings,
)
from shared.dimensions import UNVERIFIED_DIMENSIONS

HARDWARE = Path(__file__).resolve().parents[2]
MEASURED_ON = date(2027, 1, 10)
RECORD: dict[str, object] = {
    "date": MEASURED_ON.isoformat(),
    "measured_by": "a person",
    "instrument": "multimeter",
    "specimen": "board 1",
    "board_revision": "B",
    "readings": [{"quantity": "voltage", "value": "5.02 V", "limit": "4.75 V"}],
    "passed": True,
}
# Calls that create, fill, move or delete a file.
WRITING_CALLS = {
    *("open", "write", "write_text", "write_bytes", "writestr", "dump", "touch"),
    *("mkdir", "makedirs", "rename", "symlink_to", "hardlink_to", "unlink", "rmtree"),
    *("copy", "copy2", "copyfile", "copytree", "move", "replace", "extractall"),
    *("run", "call", "check_call", "check_output", "Popen", "system"),
}
# A helper from another module says so in its name.
WRITING_PREFIXES = ("write_", "save_", "copy_", "create_")


class BenchRecordTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.evidence = Path(temporary.name)
        self.check = ON_PROTOTYPE[0]

    def _findings(
        self,
        record: dict[str, object] | None = None,
        *,
        today: date = MEASURED_ON,
        revision: str | None = "B",
    ) -> tuple[str, ...]:
        path = self.evidence / f"{self.check.name}.json"
        if record is not None:
            path.write_text(json.dumps(record))
        return tuple(bench_findings(self.check, self.evidence, today, revision))

    def test_complete_record_of_this_revision_is_accepted(self) -> None:
        self.assertEqual(self._findings(RECORD), ())

    def test_missing_record_is_named(self) -> None:
        self.assertEqual(self._findings(), (f"no record {self.check.name}.json",))

    def test_each_empty_field_is_rejected(self) -> None:
        for field in ("measured_by", "instrument", "specimen"):
            for value in (" ", None, 5):
                with self.subTest(field=field, value=value):
                    (finding,) = self._findings(RECORD | {field: value})
                    self.assertIn(f"{field} is not filled in", finding)

    def test_record_without_real_readings_is_rejected(self) -> None:
        for readings, problem in (
            ([], "holds no readings"),
            (None, "holds no readings"),
            ([{"quantity": "voltage", "value": "", "limit": "4.75 V"}], "lacks"),
            ([{"quantity": "voltage", "limit": "4.75 V"}], "lacks"),
            (["5.02 V"], "lacks"),
        ):
            with self.subTest(readings=readings):
                (finding,) = self._findings(RECORD | {"readings": readings})
                self.assertIn(problem, finding)

    def test_failed_check_is_rejected(self) -> None:
        for passed in (False, None, "true", 1):
            with self.subTest(passed=passed):
                (finding,) = self._findings(RECORD | {"passed": passed})
                self.assertIn("did not pass", finding)

    def test_result_of_another_revision_does_not_count(self) -> None:
        (finding,) = self._findings(RECORD, revision="C")
        self.assertIn("not measured on revision C", finding)

    def test_loose_parts_have_no_revision(self) -> None:
        self.assertEqual(
            self._findings(RECORD | {"board_revision": None}, revision=None), ()
        )

    def test_date_must_exist_and_must_not_be_to_come(self) -> None:
        yesterday = MEASURED_ON - timedelta(days=1)
        (finding,) = self._findings(RECORD, today=yesterday)
        self.assertIn("date is to come", finding)
        for value in ("soon", None, 20270110):
            with self.subTest(value=value):
                date_finding, last = self._findings(
                    RECORD | {"date": value, "passed": False}
                )
                self.assertIn("as year-month-day, such as 2027-01-31", date_finding)
                self.assertIn("did not pass", last)

    def test_every_check_has_its_own_record(self) -> None:
        names = [check.name for check in (*BEFORE_ORDER, *ON_PROTOTYPE)]
        self.assertEqual(len(names), len(set(names)))

    def test_unconfirmed_dimensions_are_findings(self) -> None:
        self.assertEqual(
            tuple(assumption_findings({"PI_MODELS": "Measure the card."})),
            ("PI_MODELS: Measure the card.",),
        )
        self.assertEqual(
            len(tuple(assumption_findings(UNVERIFIED_DIMENSIONS))),
            len(UNVERIFIED_DIMENSIONS),
        )


class NoCodeWritesEvidenceTest(unittest.TestCase):
    """A bench record states that a person measured something. Code cannot."""

    def test_modules_that_know_the_folder_never_write(self) -> None:
        knowing: list[str] = []
        for path in sorted(HARDWARE.rglob("*.py")):
            if "generated" in path.parts or path.name.endswith("_test.py"):
                continue
            tree = ast.parse(path.read_text())
            if _knows_evidence(tree):
                knowing.append(path.name)
                with self.subTest(path=path.relative_to(HARDWARE)):
                    self.assertEqual(list(_writing_calls(tree)), [])
        self.assertIn("bench.py", knowing, "the scan no longer finds its subject")

    def test_scan_finds_a_module_that_writes_a_record(self) -> None:
        for source in (
            "from pcb.release.bench import EVIDENCE; EVIDENCE.mkdir()",
            "import pathlib; pathlib.Path('board/evidence/heat.json').open('w')",
            "import shutil; shutil.copy('result.json', bench.EVIDENCE)",
            "import os; os.replace('result.json', 'board/evidence/heat.json')",
            "from tools import write_json; write_json(case.evidence / 'heat.json')",
        ):
            tree = ast.parse(source)
            with self.subTest(source=source):
                self.assertTrue(_knows_evidence(tree))
                self.assertEqual(len(list(_writing_calls(tree))), 1)

    def test_no_test_uses_the_real_folder(self) -> None:
        """Tests write made-up records, so they must stay in folders of their own."""
        for path in sorted(HARDWARE.rglob("*_test.py")):
            if path != Path(__file__).resolve():
                with self.subTest(path=path.relative_to(HARDWARE)):
                    names = _names(ast.parse(path.read_text()))
                    self.assertNotIn("EVIDENCE", names)
        self.assertIn("EVIDENCE", _names(ast.parse("bench.EVIDENCE.mkdir()")))

    def test_scan_ignores_the_word_in_prose(self) -> None:
        self.assertFalse(_knows_evidence(ast.parse("'the evidence that it works'")))


def _knows_evidence(tree: ast.Module) -> bool:
    """Whether a module names the folder, by its constant or as part of a path."""
    return bool({"EVIDENCE", "evidence"} & _names(tree)) or any(
        "evidence" in text.split("/")
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(text := node.value, str)
    )


def _names(tree: ast.Module) -> set[str]:
    """Every variable, attribute and import that a module mentions."""
    names: set[str] = set()
    for node in ast.walk(tree):
        match node:
            case ast.Name(id=name) | ast.Attribute(attr=name) | ast.alias(name=name):
                names.add(name)
            case _:
                pass
    return names


def _writing_calls(tree: ast.Module) -> Iterator[str]:
    for node in ast.walk(tree):
        match node:
            case ast.Call(func=ast.Attribute(attr=name) | ast.Name(id=name)):
                if name in WRITING_CALLS or name.startswith(WRITING_PREFIXES):
                    yield name
            case _:
                pass


if __name__ == "__main__":
    unittest.main()
