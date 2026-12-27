"""A gate opens only on evidence it could read."""

import unittest
from collections.abc import Iterator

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

    def test_programming_error_is_not_hidden_as_a_finding(self) -> None:
        def look() -> Iterator[str]:
            raise AssertionError("bug")

        with self.assertRaises(AssertionError):
            judge("Rule check", look, met="", remedy="")


if __name__ == "__main__":
    unittest.main()
