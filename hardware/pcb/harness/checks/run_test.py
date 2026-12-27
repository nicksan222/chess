"""The check command leaves no test of this folder out."""

import subprocess
import unittest
from typing import cast
from unittest.mock import patch

from pcb.harness import Circuit, Net
from pcb.harness.checks import run


class Nets(Net):
    GROUND = "GND"


class CheckTest(unittest.TestCase):
    def test_every_test_file_belongs_to_a_suite(self) -> None:
        found = {
            path
            for pattern in ("*_test.py", "test_*.py")
            for path in run.PCB_ROOT.rglob(pattern)
            if (run.PCB_ROOT / "board/tests") not in path.parents
            # Holds no test of its own; it lets standard discovery find the others.
            and path.name != "test_all.py"
        }
        covered = {
            path
            for directory, pattern in run.SUITES
            for path in directory.rglob(pattern)
        }
        self.assertIn(run.PCB_ROOT / "release/gate_test.py", found)
        self.assertEqual(found, covered)

    def test_every_suite_runs(self) -> None:
        with patch.object(subprocess, "run") as started:
            run.check(Circuit(Nets), electrical=False)
        folders = [
            command[command.index("-s") + 1]
            for call in started.call_args_list
            if (command := cast(tuple[str, ...], call.args[0]))
        ]
        self.assertEqual(folders, [str(directory) for directory, _ in run.SUITES])
