"""Check what the pull-request report says about files that the generator wrote."""

from __future__ import annotations

import contextlib
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from pcb.harness.base.pcbnew.design_rules import DesignRules, RuleArea, write_rules
from pcb.harness.base.pcbnew.render.feature_board_test import LAYOUT, feature_board
from pcb.harness.base.pcbnew.render.report import write_report
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings

from .pr_report import GENERATED, board_snapshot, build_report, design_rules

NAME = "chess-board"
WEST = RuleArea("West", (-29, -19, -2, 19), 0.2, 0.2, 0.6, 0.3)
EAST = replace(WEST, name="East", area=(2, -19, 29, 19))
RULES = DesignRules(RoutingSettings(), areas=(WEST, EAST))
FINER_RULES = replace(
    RULES, process_clearance_mm=0.15, areas=(WEST, replace(EAST, clearance_mm=0.15))
)
NO_FINDINGS: dict[str, object] = {"violations": [], "sheets": []}


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class BoardSnapshotTest(unittest.TestCase):
    def test_areas_without_copper_are_not_reported_as_copper(self) -> None:
        """KiCad stores them as zones too, but they hold no net and no copper."""
        from pcb.harness.base.pcbnew.render.board import write_board

        with tempfile.TemporaryDirectory() as directory:
            path = write_board(feature_board(), Path(directory) / "board.kicad_pcb")
            snapshot = board_snapshot(path)
        self.assertEqual(len(snapshot.zones), len(LAYOUT.planes))
        self.assertEqual({zone.net_name for zone in snapshot.zones}, {"+5V", "GND"})


class DesignRulesTest(unittest.TestCase):
    def test_a_rule_is_known_by_its_name_whatever_its_indent(self) -> None:
        text = (
            b"(version 1)\n"
            b'(rule "Gap"\n  (constraint clearance (min 0.3mm)))\n'
            b'(rule "Width"\n    (constraint track_width (min 0.31mm)))\n'
        )
        self.assertEqual(
            design_rules(None, text),
            {
                "Gap": "(constraint clearance (min 0.3mm))",
                "Width": "(constraint track_width (min 0.31mm))",
            },
        )

    def test_a_board_without_rule_files_has_no_rules(self) -> None:
        self.assertEqual(design_rules(None, None), {})


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and shutil.which("kicad-cli"), "KiCad required"
)
class ReportTest(unittest.TestCase):
    """A repository whose only commit holds one export, compared with a later one."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.enterContext(contextlib.chdir(temporary.name))
        self.export(RULES)
        for command in (
            ("init", "--quiet"),
            ("add", "."),
            ("commit", "--quiet", "--no-verify", "--message", "base"),
        ):
            identity = ("-c", "user.name=test", "-c", "user.email=test@example.invalid")
            subprocess.run(("git", *identity, *command), check=True)

    @staticmethod
    def export(rules: DesignRules) -> None:
        """Write anew what the report reads. Only KiCad's findings are made up."""
        from pcb.harness.base.pcbnew.render.project import write_schematic_project
        from pcb.harness.checks.pcbnew.netlist import apply_netlist

        shutil.rmtree(GENERATED, ignore_errors=True)
        GENERATED.mkdir(parents=True)
        circuit, netlist = feature_board(), GENERATED / "netlist.xml"
        project = write_schematic_project(circuit, GENERATED, NAME)
        subprocess.run(
            (
                *("kicad-cli", "sch", "export", "netlist", "--format", "kicadxml"),
                *("-o", str(netlist), str(project.with_suffix(".kicad_sch"))),
            ),
            check=True,
            capture_output=True,
        )
        board = project.with_suffix(".kicad_pcb")
        apply_netlist(circuit, netlist, board, GENERATED / "netlist.json")
        write_rules(circuit, rules, GENERATED, NAME)
        for report in ("erc.json", "drc.json"):
            (GENERATED / report).write_text(json.dumps(NO_FINDINGS))
        tests: dict[str, object] = {"complete": True, "planned": 12, "passed": 12}
        write_report(circuit, GENERATED, NAME, (), tests)

    def report(self) -> str:
        return build_report(
            base_ref="HEAD",
            head_ref="HEAD",
            current=GENERATED,
            repository=None,
            run_url=None,
        )

    def test_an_equal_export_changes_nothing(self) -> None:
        self.export(RULES)
        report = self.report()
        self.assertIn("<!-- pcb-design-changed: false -->", report)
        self.assertIn("**Revision B: No electrical, placement, rule, or", report)
        self.assertIn("| Design rules | 0 settings changed |", report)
        self.assertIn("- Circuit tests: 12 of 12 passed", report)

    def test_a_changed_rule_alone_is_a_design_change(self) -> None:
        """The rule file alone, or the limits in the project file as well."""
        for rules, changes in (
            (
                replace(RULES, areas=(WEST, replace(EAST, clearance_mm=0.25))),
                ("`East clearance`: `(condition ", "(min 0.25mm)"),
            ),
            (
                FINER_RULES,
                ("`min_clearance`: `0.2` → `0.15`", "(min 0.15mm)"),
            ),
            (
                replace(RULES, areas=(EAST, WEST)),
                ("| 0 settings changed, other order |",),
            ),
        ):
            with self.subTest(changes=changes):
                self.export(rules)
                report = self.report()
                self.assertIn("<!-- pcb-design-changed: true -->", report)
                for change in changes:
                    self.assertIn(change, report)

    def test_a_changed_limit_comes_before_the_named_rules(self) -> None:
        """A long list is cut at its end, and a limit counts for the whole board."""
        self.export(FINER_RULES)
        report = self.report()
        limit, rule = report.index("`min_clearance`"), report.index("`East clearance`")
        self.assertLess(limit, rule)


if __name__ == "__main__":
    unittest.main()
