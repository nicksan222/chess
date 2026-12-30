"""Local clearance rules are scoped to the actual placed package, on its own face."""

import importlib.util
import json
import re
import shutil
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import cast

from pcb.harness import (
    BoardComponent,
    Circuit,
    CopperLayer,
    PackageClearance,
    PackageRouting,
    Placement,
    Point,
    Side,
    Trace,
)
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board

from .design_rules import DesignRules, RuleArea, write_rules
from .routing.settings import RoutingSettings
from .rule_area_test import copper_findings


class DesignRulesTest(unittest.TestCase):
    def test_local_exception_uses_instance_reference_and_bottom_face(self) -> None:
        sample = sample_board()
        part = cast(BoardComponent[Pin], sample.components()[0])
        circuit = Circuit(Nets, outline=sample.outline)
        circuit.place(
            BoardComponent,
            reference="Protection",
            definition=replace(
                part.definition,
                routing=PackageRouting(clearance=PackageClearance(0.16, 0.2, 0.6)),
            ),
            placement=Placement(0, 0, side=Side.BOTTOM),
            purpose="scoped package rule",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
        with tempfile.TemporaryDirectory() as directory:
            destination = Path(directory)
            project = destination / "test.kicad_pro"
            project.write_text(
                json.dumps(
                    {
                        "board": {
                            "design_settings": {"rules": {}, "rule_severities": {}}
                        },
                        "net_settings": {"classes": [{}]},
                    }
                )
            )
            write_rules(circuit, DesignRules(RoutingSettings()), destination, "test")
            text = (destination / "test.kicad_dru").read_text()
            named = re.findall(
                r"(memberOfFootprint|intersectsCourtyard)\('(.*?)'\)", text
            )
            self.assertEqual(
                set(named),
                {
                    ("memberOfFootprint", "Protection"),
                    ("intersectsCourtyard", "Protection"),
                },
            )
            self.assertIn('(layer "B.Cu")', text)
            self.assertNotIn('(layer "F.Cu")', text)
            self.assertEqual(
                DesignRules(RoutingSettings()).minimums(circuit), (0.16, 0.2)
            )

    def test_routing_cannot_relax_the_declared_process_floor(self) -> None:
        with self.assertRaisesRegex(ValueError, "process floors"):
            DesignRules(RoutingSettings(clearance_mm=0.1))


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and shutil.which("kicad-cli"), "KiCad required"
)
class NarrowJointTest(unittest.TestCase):
    def test_joint_narrower_than_the_finest_track_is_found(self) -> None:
        """The pad ends at x = 1.5 mm, and the track begins with a half circle."""
        fine = RuleArea("Fine", (-9, -4, -8, -3), 0.15, 0.16, 0.6, 0.3)
        rules = DesignRules(RoutingSettings(), areas=(fine,))
        for overlap_mm, expected in ((0.01, {"connection_width": 1}), (0.05, {})):
            circuit = sample_board()
            start = Point(1.5 + 0.31 / 2 - overlap_mm, 0)
            circuit.trace(Trace(Nets.GROUND, start, Point(5, 0), CopperLayer.TOP, 0.31))
            with self.subTest(overlap_mm):
                self.assertEqual(copper_findings(circuit, rules), expected)


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and importlib.util.find_spec("cadquery"),
    "KiCad and CadQuery required",
)
class SavedRulesTest(unittest.TestCase):
    def test_later_steps_leave_the_rules_of_the_project_alone(self) -> None:
        """KiCad would save its own settings with the board, over the rules."""
        from .render.fill import fill_planes
        from .render.models import attach_models
        from .render.project import write_schematic_project

        circuit = sample_board()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = write_schematic_project(circuit, root, "fixture")
            write_rules(circuit, DesignRules(RoutingSettings()), root, "fixture")
            written = project.read_text()
            self.assertIn('"min_connection": 0.31', written)
            fill_planes(project.with_suffix(".kicad_pcb"))
            attach_models(circuit, project.with_suffix(".kicad_pcb"))
            self.assertEqual(project.read_text(), written)
