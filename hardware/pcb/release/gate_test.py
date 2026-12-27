"""A gate opens only on evidence it could read."""

import unittest
from collections.abc import Iterator
from pathlib import Path

from pcb.release.gate import judge


class JudgeTest(unittest.TestCase):
    def test_without_findings_the_gate_is_met_and_says_why(self) -> None:
        gate = judge("Rule check", lambda: (), met="0 findings", remedy="fix them")
        self.assertTrue(gate.met)
        self.assertEqual(gate.detail, "0 findings")

    def test_every_finding_is_shown_with_what_would_meet_the_gate(self) -> None:
        gate = judge(
            "Rule check", lambda: ("track", "via"), met="0 findings", remedy="fix them"
        )
        self.assertFalse(gate.met)
        self.assertEqual(gate.detail, "track\nvia\nTo meet it: fix them")

    def test_notes_are_kept_whatever_the_answer_is(self) -> None:
        for look in (lambda: (), lambda: ("track",)):
            gate = judge("Parts", look, met="", remedy="", notes=("accepted",))
            with self.subTest(met=gate.met):
                self.assertEqual(gate.notes, ("accepted",))

    def test_missing_file_leaves_the_gate_open(self) -> None:
        """A check that could not look has not passed, and must not end the command."""

        def look() -> Iterator[str]:
            yield "first finding"
            raise FileNotFoundError("drc.json")

        gate = judge("Rule check", look, met="0 findings", remedy="generate")
        self.assertFalse(gate.met)
        self.assertEqual(
            gate.detail.splitlines(),
            [
                "first finding",
                "cannot be judged: FileNotFoundError: drc.json",
                "To meet it: generate",
            ],
        )

    def test_missing_file_or_entry_is_named_in_plain_words(self) -> None:
        def look_for_file() -> Iterator[str]:
            yield Path("/nowhere/drc.json").read_text()

        def look_for_entry() -> Iterator[str]:
            yield {"part": "R1"}["Designator"]

        for look, reason in (
            (look_for_file, "cannot be judged: drc.json is missing"),
            (
                look_for_entry,
                "cannot be judged: a file has no entry named 'Designator'",
            ),
        ):
            gate = judge("Rule check", look, met="", remedy="generate")
            with self.subTest(reason):
                self.assertEqual(gate.detail.splitlines()[0], reason)

    def test_programming_error_is_not_hidden_as_a_finding(self) -> None:
        def look() -> Iterator[str]:
            raise AssertionError("bug")

        with self.assertRaises(AssertionError):
            judge("Rule check", look, met="", remedy="")


if __name__ == "__main__":
    unittest.main()
