"""No check of KiCad is switched off without a reason, and none stays on the list for free."""

import json
import tempfile
import unittest
from pathlib import Path

from .ignored_checks import (
    IGNORED_CHECKS,
    require_explained_checks,
    switch_on_checks,
)

EXPLAINED = dict.fromkeys(IGNORED_CHECKS, "ignore")


class IgnoredChecksTest(unittest.TestCase):
    def _require(self, severities: dict[str, str]) -> None:
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "board.kicad_pro"
            settings = {"design_settings": {"rule_severities": severities}}
            project.write_text(json.dumps({"board": settings}))
            require_explained_checks(project)

    def test_project_may_leave_out_only_what_is_explained(self) -> None:
        self._require({**EXPLAINED, "clearance": "error", "silk_overlap": "warning"})
        for check in ("clearance", "unconnected_items", "a_check_of_tomorrow"):
            with self.subTest(check), self.assertRaisesRegex(ValueError, check):
                self._require({**EXPLAINED, check: "ignore"})

    def test_reason_that_nothing_needs_any_more_is_rejected(self) -> None:
        for check in IGNORED_CHECKS:
            with self.subTest(check), self.assertRaisesRegex(ValueError, check):
                self._require({**EXPLAINED, check: "warning"})

    def test_every_other_check_is_switched_on(self) -> None:
        severities = {**EXPLAINED, "pth_inside_courtyard": "ignore", "silk": "warning"}
        switch_on_checks({"rule_severities": severities})
        self.assertEqual(
            severities,
            {**EXPLAINED, "pth_inside_courtyard": "error", "silk": "warning"},
        )


if __name__ == "__main__":
    unittest.main()
