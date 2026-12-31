"""Generation must execute pytest functions, including parameterized cases."""

import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from typing import cast
from unittest.mock import patch

from . import suite
from .suite import run_suite


class SuiteTest(unittest.TestCase):
    def test_runs_plain_and_parameterized_pytest_cases(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            tests = root / "tests"
            tests.mkdir()
            (tests / "example_test.py").write_text(
                'import pytest\n@pytest.mark.parametrize("value", [1, 2])\n'
                "def test_value(value):\n    assert value > 0\n"
                "def test_plain():\n    assert True\n"
            )
            result = run_suite(tests, root / "report")
            self.assertEqual(result["passed"], 3)
            self.assertIs(result["complete"], True)

    def test_failure_is_recorded_and_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            tests = root / "tests"
            tests.mkdir()
            (tests / "example_test.py").write_text(
                "def test_bad():\n    assert False\n"
            )
            with self.assertRaisesRegex(ValueError, "electrical tests failed"):
                run_suite(tests, root / "report")
            result = cast(
                dict[str, object],
                json.loads((root / "report/results.json").read_text()),
            )
            self.assertFalse(result["complete"])
            self.assertEqual(result["failed"], 1)

    def test_the_files_run_at_once_and_write_one_report(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            tests = root / "tests"
            tests.mkdir()
            for name, other in (("a", "b"), ("b", "a")):
                # Each one passes only while the other one runs as well.
                (tests / f"{name}_test.py").write_text(
                    "import time\nfrom pathlib import Path\n"
                    f"def test_{name}():\n"
                    f"    Path({str(root)!r}, {name!r}).touch()\n"
                    "    end = time.monotonic() + 30\n"
                    f"    while not Path({str(root)!r}, {other!r}).exists():\n"
                    "        assert time.monotonic() < end\n"
                )
            with patch.object(os, "cpu_count", return_value=2):
                result = run_suite(tests, root / "report")
            log = (root / "report/tests.log").read_text()
            report = (root / "report/junit.xml").read_text()
        self.assertEqual(result["passed"], 2)
        self.assertIs(result["complete"], True)
        for name in "ab":
            self.assertIn(f"::test_{name} PASSED", log)
            self.assertIn(f'name="test_{name}"', report)

    def test_a_file_that_does_not_pass_fails_the_suite(self) -> None:
        for content in (
            "def test_bad():\n    assert False\n",
            "",
            # It ends its process as if all was well, and leaves no report.
            "import os\ndef test_lost():\n    os._exit(0)\n",
        ):
            with (
                self.subTest(content=content),
                tempfile.TemporaryDirectory() as temporary,
                patch.object(os, "cpu_count", return_value=2),
            ):
                root = Path(temporary)
                tests = root / "tests"
                tests.mkdir()
                (tests / "bad_test.py").write_text(content)
                (tests / "good_test.py").write_text("def test_good():\n    pass\n")
                with self.assertRaisesRegex(ValueError, "electrical tests failed"):
                    run_suite(tests, root / "report")

    def test_an_interrupt_leaves_out_the_files_that_wait(self) -> None:
        started: list[int] = []

        def interrupted(*_arguments: object, **_options: object) -> None:
            started.append(len(started))
            if len(started) == 1:
                raise KeyboardInterrupt
            time.sleep(1)

        with (
            tempfile.TemporaryDirectory() as temporary,
            patch.object(os, "cpu_count", return_value=1),
            patch.object(subprocess, "run", side_effect=interrupted),
        ):
            for number in range(6):
                Path(temporary, f"test_{number}.py").touch()
            with self.assertRaises(KeyboardInterrupt):
                run_suite(Path(temporary), Path(temporary) / "report")
        self.assertLess(len(started), 6)

    def test_a_folder_without_test_files_is_refused(self) -> None:
        with (
            tempfile.TemporaryDirectory() as temporary,
            self.assertRaisesRegex(ValueError, "no test files"),
        ):
            run_suite(Path(temporary), Path(temporary) / "report")

    def test_a_suite_that_takes_too_long_names_the_test_it_stopped_in(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            tests = root / "tests"
            tests.mkdir()
            (tests / "example_test.py").write_text(
                "import time\ndef test_quick():\n    pass\n"
                "def test_endless():\n    time.sleep(600)\n"
            )
            with (
                patch.object(suite, "LIMIT_SECONDS", 10),
                self.assertRaisesRegex(
                    TimeoutError,
                    r"longer than 10 s; stopped in:\nexample_test.py: .*test_endless$",
                ),
            ):
                run_suite(tests, root / "report")
            log = (root / "report/tests.log").read_text()
        self.assertRegex(log, "test_quick PASSED")

    def test_skip_and_empty_suite_are_incomplete(self) -> None:
        for content in (
            'import pytest\ndef test_skip():\n    pytest.skip("missing input")\n',
            "",
        ):
            with (
                self.subTest(content=content),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                tests = root / "tests"
                tests.mkdir()
                (tests / "example_test.py").write_text(content)
                if content:
                    self.assertIs(run_suite(tests, root / "report")["complete"], False)
                else:
                    with self.assertRaises(ValueError):
                        run_suite(tests, root / "report")
