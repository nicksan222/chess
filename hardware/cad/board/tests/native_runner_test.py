"""The runner of the native tests reports every failure and never tests a missing build."""

import subprocess
import unittest
from collections.abc import Callable

from cad.board.native_tests import BUILD, failures, modules_named


def runner(
    calls: list[str], failing: str = ""
) -> Callable[[str], subprocess.CompletedProcess[str]]:
    def run(task: str) -> subprocess.CompletedProcess[str]:
        calls.append(task)
        return subprocess.CompletedProcess(
            [task], int(task == failing), f"{task} ran", "."
        )

    return run


class NativeRunnerTest(unittest.TestCase):
    def test_every_module_runs_after_one_build(self) -> None:
        calls: list[str] = []
        self.assertEqual(failures(runner(calls), ("a", "b", "c")), {})
        self.assertEqual(calls[0], BUILD)
        self.assertEqual(sorted(calls[1:]), ["a", "b", "c"])

    def test_a_failed_module_is_named_and_the_others_still_run(self) -> None:
        calls: list[str] = []
        self.assertEqual(failures(runner(calls, "b"), ("a", "b", "c")), {"b": "b ran."})
        self.assertEqual(len(calls), 4)

    def test_nothing_runs_on_a_failed_build(self) -> None:
        calls: list[str] = []
        self.assertEqual(failures(runner(calls, BUILD), ("a",)), {BUILD: "build ran."})
        self.assertEqual(calls, [BUILD])

    def test_modules_are_chosen_by_a_part_of_their_name(self) -> None:
        self.assertIn("assembly_test.py", modules_named())
        self.assertEqual(modules_named(["assembly_t"]), ("assembly_test.py",))
        with self.assertRaisesRegex(ValueError, "no such test"):
            modules_named(["no such test"])


if __name__ == "__main__":
    unittest.main()
