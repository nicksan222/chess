"""Each command runs its own steps, and the release command reports what it found."""

import io
import unittest
from collections.abc import Callable
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from cad.components.electronics.display_picture import SCREENSHOT
from pcb.__main__ import main
from pcb.release.accepted_parts import ACCEPTED_PARTS
from pcb.release.command import Verdict
from pcb.release.gate import Stage
from pcb.release.gates import ReleaseCase

HARDWARE = Path(__file__).resolve().parents[3]


class CommandLineTest(unittest.TestCase):
    """Replace every step of the pipeline, so that only their order is tested."""

    def setUp(self) -> None:
        self.ran: list[str] = []
        self.electrical: list[object] = []
        self.failing = ""
        for name in ("quality", "Board", "check", "generate"):
            self.enterContext(patch(f"pcb.__main__.{name}", self._step(name)))
        self.output = io.StringIO()
        self.enterContext(redirect_stdout(self.output))
        self.enterContext(redirect_stderr(self.output))

    def _step(self, name: str) -> Callable[..., None]:
        def run(*_: object, electrical: object = None) -> None:
            self.ran.append(name)
            if name == "check":
                self.electrical.append(electrical)
            if name == self.failing:
                raise ValueError(f"{name} failed")

        return run

    def call(self, *arguments: str) -> None:
        with patch("sys.argv", ["pcb", *arguments]):
            main()


class ReviewPipelineTest(CommandLineTest):
    def test_review_leaves_electrical_suite_to_generation(self) -> None:
        self.call("review")
        self.assertEqual(self.ran, ["quality", "Board", "check", "generate"])
        self.assertEqual(self.electrical, [False])

    def test_standalone_check_includes_electrical_suite(self) -> None:
        self.call("check")
        self.assertEqual(self.ran, ["quality", "Board", "check"])
        self.assertEqual(self.electrical, [True])

    def test_generate_and_quality_run_nothing_else(self) -> None:
        self.call("generate")
        self.call("quality")
        self.assertEqual(self.ran, ["generate", "quality"])

    def test_failed_check_prevents_generation(self) -> None:
        self.failing = "check"
        with self.assertRaisesRegex(ValueError, "check failed"):
            self.call("review")
        self.assertEqual(self.ran, ["quality", "Board", "check"])

    def test_failed_quality_prevents_checks_and_generation(self) -> None:
        self.failing = "quality"
        with self.assertRaisesRegex(ValueError, "quality failed"):
            self.call("review")
        self.assertEqual(self.ran, ["quality"])


class ReleaseTest(CommandLineTest):
    def setUp(self) -> None:
        super().setUp()
        self.judged: list[tuple[Stage, ReleaseCase]] = []
        self.verdict = Verdict(met=True, text="All gates are met.")

        def release(stage: Stage, case: ReleaseCase, _: Path) -> Verdict:
            self.judged.append((stage, case))
            return self.verdict

        self.enterContext(patch("pcb.__main__.release", release))
        self.enterContext(patch("pcb.__main__.source_digest", return_value="digest"))

        self.asked_git: set[Path] = set()

        def uncommitted_files(repository: Path, paths: tuple[str, ...]) -> tuple[()]:
            self.asked_git.update(repository / path for path in paths)
            return ()

        self.enterContext(patch("pcb.__main__.uncommitted_files", uncommitted_files))

    def test_open_stage_is_explained_and_fails(self) -> None:
        self.verdict = Verdict(met=False, text="OPEN  Sourcing")
        with self.assertRaises(SystemExit) as stopped:
            self.call("release", "--stage", "prototype")
        self.assertEqual(stopped.exception.code, 1)
        self.assertIn("OPEN  Sourcing", self.output.getvalue())

    def test_met_stage_succeeds_and_runs_no_other_step(self) -> None:
        self.call("release", "--stage", "prototype")
        self.assertIn("All gates are met.", self.output.getvalue())
        self.assertEqual(self.ran, [])

    def test_board_is_judged_as_it_is_today(self) -> None:
        self.call("release", "--stage", "proven")
        ((stage, case),) = self.judged
        self.assertIs(stage, Stage.PROVEN)
        age = datetime.now().astimezone().date() - case.today
        self.assertIn(age.days, (0, 1), "midnight may pass during the test")
        self.assertEqual(case.source_digest, "digest")
        self.assertEqual(case.generated.parts[-2:], ("pcb", "generated"))
        self.assertEqual(case.printed_parts, HARDWARE / "cad/generated")
        self.assertEqual(case.evidence, case.generated.parent / "board/evidence")
        self.assertTrue(any(case.tests.glob("*_test.py")))
        self.assertIs(case.accepted_parts, ACCEPTED_PARTS)

    def test_everything_that_is_ordered_must_be_committed(self) -> None:
        self.call("release", "--stage", "prototype")
        for folder in ("shared", "pcb", "cad"):
            with self.subTest(folder):
                self.assertIn(HARDWARE / folder, self.asked_git)
        # The CAD fingerprint reads it for the menu on the glass.
        self.assertIn(SCREENSHOT, self.asked_git)

    def test_stage_must_be_named(self) -> None:
        """A bare `release` must not be read as either answer."""
        for arguments in (("release",), ("release", "--stage", "final")):
            with self.subTest(arguments), self.assertRaises(SystemExit) as stopped:
                self.call(*arguments)
            self.assertEqual(stopped.exception.code, 2)
        self.assertEqual(self.judged, [])


if __name__ == "__main__":
    unittest.main()
