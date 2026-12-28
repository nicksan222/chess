"""Rule areas must relax copper inside their rectangle, and only there."""

import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import TypedDict, cast

from pcb.harness import (
    BoardComponent,
    Circuit,
    CopperLayer,
    Net,
    Placement,
    Point,
    Trace,
    Via,
)
from pcb.harness.base.pcbnew.layout import BoardLayout, Plane
from pcb.harness.base.pcbnew.outline import BoardOutline
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board

from .design_rules import DesignRules, RuleArea, write_rules
from .routing.settings import RoutingSettings

STRIP = RuleArea("Strip", (0, -8, 18, 8), 0.2, 0.2, 0.6, 0.3)
CONNECTOR = RuleArea("Connector", (10, 0, 16, 6), 0.15, 0.16, 0.5, 0.25)
# The connector's 0.5/0.25 mm via has a thinner ring than the default floor.
BOARD = DesignRules(RoutingSettings(), process_annular_ring_mm=0.125)
# KiCad's names for the findings that these rules can cause.
JUDGED = (
    "clearance",
    "track_width",
    "connection_width",
    "via_diameter",
    "annular_width",
    "drill_out_of_range",
    "hole_clearance",
    "shorting_items",
    "tracks_crossing",
    "items_not_allowed",
)


class _Violation(TypedDict):
    type: str


class _Report(TypedDict):
    violations: list[_Violation]


class RuleAreaTest(unittest.TestCase):
    def test_the_name_must_survive_a_rule_condition(self) -> None:
        for name in ("", "A", "B", "Strip*", "it's", 'a"b', "1st"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "name"):
                RuleArea(name, (0, 0, 1, 1), 0.2, 0.2, 0.6, 0.3)

    def test_the_rectangle_must_be_ordered_and_finite(self) -> None:
        for area in ((1, 0, 0, 1), (0, 1, 1, 0), (0, 0, 0, 1), (0, 0, float("inf"), 1)):
            with self.subTest(area=area), self.assertRaisesRegex(ValueError, "ordered"):
                RuleArea("Strip", area, 0.2, 0.2, 0.6, 0.3)

    def test_an_area_stays_between_the_process_and_the_board(self) -> None:
        for area, message in (
            (RuleArea("Thin", (0, 0, 1, 1), 0.1, 0.2, 0.6, 0.3), "process floors"),
            (RuleArea("Tight", (0, 0, 1, 1), 0.2, 0.1, 0.6, 0.3), "process floors"),
            (RuleArea("Ring", (0, 0, 1, 1), 0.2, 0.2, 0.5, 0.3), "process floors"),
            (RuleArea("Drill", (0, 0, 1, 1), 0.2, 0.2, 0.6, 0.15), "process floors"),
            (RuleArea("Wide", (0, 0, 1, 1), 0.5, 0.2, 0.6, 0.3), "stricter"),
            (RuleArea("Apart", (0, 0, 1, 1), 0.2, 0.5, 0.6, 0.3), "stricter"),
            (RuleArea("Large", (0, 0, 1, 1), 0.2, 0.2, 1.0, 0.4), "stricter"),
            (RuleArea("Bored", (0, 0, 1, 1), 0.2, 0.2, 0.9, 0.5), "stricter"),
        ):
            with (
                self.subTest(name=area.name),
                self.assertRaisesRegex(ValueError, f"{area.name}.*{message}"),
            ):
                DesignRules(RoutingSettings(), areas=(area,))

    def test_an_area_may_touch_the_board_edge_but_not_pass_it(self) -> None:
        outline = BoardOutline(40, 20)
        whole = RuleArea("Whole", (-20, -10, 20, 10), 0.2, 0.2, 0.6, 0.3)
        whole.require_on(outline)
        for side in range(4):
            area = list(whole.area)
            area[side] *= 1.01
            with (
                self.subTest(area=area),
                self.assertRaisesRegex(ValueError, "Whole reaches past the board"),
            ):
                left, bottom, right, top = area
                replace(whole, area=(left, bottom, right, top)).require_on(outline)

    def test_names_must_be_unique(self) -> None:
        with self.assertRaisesRegex(ValueError, "unique"):
            DesignRules(RoutingSettings(), areas=(STRIP, STRIP))

    def test_project_minimums_follow_the_finest_area(self) -> None:
        rules = replace(BOARD, areas=(STRIP, CONNECTOR))
        self.assertEqual(rules.minimums(sample_board()), (0.16, 0.15))

    def test_a_board_without_areas_gets_no_area_rules(self) -> None:
        """Via rules appear only where an area can differ from the board."""
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "plain.kicad_pro").write_text(
                json.dumps(
                    {
                        "board": {
                            "design_settings": {"rules": {}, "rule_severities": {}}
                        },
                        "net_settings": {"classes": [{}]},
                    }
                )
            )
            write_rules(sample_board(), DesignRules(RoutingSettings()), root, "plain")
            self.assertEqual(
                (root / "plain.kicad_dru").read_text(),
                "(version 1)\n"
                '(rule "Board clearance"\n'
                "  (constraint clearance (min 0.3mm)))\n"
                '(rule "Board track width"\n'
                "  (condition \"A.Type == 'Track'\")\n"
                "  (constraint track_width (min 0.31mm)))\n",
            )


def copper_findings[BoardNet: Net](
    circuit: Circuit[BoardNet], rules: DesignRules
) -> Counter[str]:
    """Save the circuit with its rules and count what KiCad's own check rejects."""
    from pcb.harness.base.pcbnew.render.project import write_schematic_project

    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        write_schematic_project(circuit, root, "fixture")
        write_rules(circuit, rules, root, "fixture")
        subprocess.run(
            (
                "kicad-cli",
                "pcb",
                "drc",
                "--format",
                "json",
                "--severity-all",
                "-o",
                str(root / "drc.json"),
                str(root / "fixture.kicad_pcb"),
            ),
            capture_output=True,
            check=True,
            timeout=60,
        )
        report = cast(_Report, json.loads((root / "drc.json").read_text()))
    found = Counter(violation["type"] for violation in report["violations"])
    return Counter({name: found[name] for name in JUDGED if found[name]})


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and shutil.which("kicad-cli"), "KiCad required"
)
class NativeRuleAreaTest(unittest.TestCase):
    """KiCad's own rule check decides; the text of the rules proves nothing."""

    def findings(
        self,
        copper: Callable[[Circuit[Nets]], None],
        areas: tuple[RuleArea, ...] = (STRIP,),
    ) -> Counter[str]:
        circuit = Circuit(Nets, outline=BoardOutline(40, 20))
        self.place_sample(circuit)
        copper(circuit)
        return copper_findings(circuit, replace(BOARD, areas=areas))

    @staticmethod
    def place_sample(circuit: Circuit[Nets]) -> None:
        sample = cast(BoardComponent[Pin], sample_board().components()[0])
        circuit.place(
            BoardComponent,
            reference="U1",
            definition=sample.definition,
            placement=Placement(-16, 7),
            purpose="puts both nets on the board",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )

    @staticmethod
    def pair(
        left: float, right: float, width: float, gap: float, y: float = 0
    ) -> Callable[[Circuit[Nets]], None]:
        """Two parallel tracks of different nets."""

        def copper(circuit: Circuit[Nets]) -> None:
            for net, offset in ((Nets.POWER, 0.0), (Nets.GROUND, width + gap)):
                circuit.trace(
                    Trace(
                        net,
                        Point(left, y + offset),
                        Point(right, y + offset),
                        CopperLayer.TOP,
                        width,
                    )
                )

        return copper

    @staticmethod
    def via(
        x: float, y: float, diameter: float, drill: float
    ) -> Callable[[Circuit[Nets]], None]:
        def copper(circuit: Circuit[Nets]) -> None:
            circuit.via(Via(Nets.POWER, Point(x, y), diameter, drill))

        return copper

    def test_fine_copper_passes_inside_the_area(self) -> None:
        self.assertEqual(self.findings(self.pair(4, 14, 0.2, 0.2)), {})
        self.assertEqual(self.findings(self.via(8, 0, 0.6, 0.3)), {})

    def test_the_area_holds_on_every_copper_layer(self) -> None:
        for layer in (CopperLayer.INNER_1, CopperLayer.INNER_4, CopperLayer.BOTTOM):

            def copper(circuit: Circuit[Nets], layer: CopperLayer = layer) -> None:
                circuit.layout = BoardLayout(copper_layers=6)
                for net, y in ((Nets.POWER, 0.0), (Nets.GROUND, 0.4)):
                    circuit.trace(Trace(net, Point(4, y), Point(14, y), layer, 0.2))

            with self.subTest(layer=layer):
                self.assertEqual(self.findings(copper), {})

    def test_a_plane_flows_through_the_area(self) -> None:
        import pcbnew

        from .render.board import render_board
        from .render.rule_area import draw_rule_areas
        from .render.units import native_point

        circuit = Circuit(Nets, outline=BoardOutline(40, 20))
        circuit.layout = BoardLayout(
            copper_layers=4, planes=(Plane(Nets.GROUND, CopperLayer.INNER_1),)
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plane.kicad_pcb"
            self.place_sample(circuit)
            pcbnew.SaveBoard(str(path), render_board(circuit))
            draw_rule_areas(circuit, (STRIP,), path)
            board = pcbnew.LoadBoard(str(path))
        (plane,) = (zone for zone in board.Zones() if not zone.GetIsRuleArea())
        pcbnew.ZONE_FILLER(board).Fill([plane])
        fill = plane.GetFilledPolysList(plane.GetLayer())
        self.assertTrue(fill.Contains(native_point(Point(9, 0), BoardOutline(40, 20))))

    def test_the_same_copper_fails_outside_the_area(self) -> None:
        self.assertEqual(
            self.findings(self.pair(-14, -4, 0.2, 0.2)),
            {"clearance": 1, "track_width": 2},
        )
        self.assertEqual(
            self.findings(self.via(-8, 0, 0.6, 0.3)),
            {"via_diameter": 1, "annular_width": 1, "drill_out_of_range": 1},
        )

    def test_an_area_that_is_not_declared_relaxes_nothing(self) -> None:
        self.assertEqual(
            self.findings(self.pair(4, 14, 0.2, 0.2), areas=()),
            {"clearance": 1, "track_width": 2},
        )

    def test_copper_that_leaves_the_area_keeps_the_boards_rules(self) -> None:
        self.assertEqual(
            self.findings(self.pair(-4, 14, 0.2, 0.2)),
            {"clearance": 1, "track_width": 2},
        )

    def test_an_area_off_the_board_is_not_written(self) -> None:
        shifted = replace(STRIP, area=(0, 32, 18, 48))
        with self.assertRaisesRegex(ValueError, "Strip reaches past the board"):
            self.findings(self.pair(4, 14, 0.2, 0.2), areas=(shifted,))

    def test_the_small_gap_needs_both_tracks_inside(self) -> None:
        """One track lies inside, the other across the upper border, 0.2 mm away."""

        def copper(circuit: Circuit[Nets]) -> None:
            for net, y, width in ((Nets.POWER, 7.7, 0.2), (Nets.GROUND, 8.155, 0.31)):
                circuit.trace(
                    Trace(net, Point(4, y), Point(14, y), CopperLayer.TOP, width)
                )

        self.assertEqual(self.findings(copper), {"clearance": 1})

    def test_a_slanted_track_may_not_touch_the_border(self) -> None:
        """KiCad tests a round track end as a polygon a little larger than it is."""

        def track(gap: float) -> Callable[[Circuit[Nets]], None]:
            start, end = Point(0.1 + gap, 0), Point(6, 3.4)

            def copper(circuit: Circuit[Nets]) -> None:
                circuit.trace(Trace(Nets.POWER, start, end, CopperLayer.TOP, 0.2))

            return copper

        self.assertEqual(self.findings(track(0)), {"track_width": 1})
        self.assertEqual(self.findings(track(0.01)), {})

    def test_the_area_has_its_own_floor(self) -> None:
        self.assertEqual(
            self.findings(self.pair(4, 14, 0.18, 0.17)),
            {"clearance": 1, "track_width": 2},
        )
        self.assertEqual(
            self.findings(self.via(8, 0, 0.5, 0.25)),
            {"via_diameter": 1, "annular_width": 1, "drill_out_of_range": 1},
        )

    def test_the_area_declared_last_wins_where_two_overlap(self) -> None:
        fine = self.pair(11, 15, 0.15, 0.16, y=3)
        self.assertEqual(self.findings(fine, (STRIP, CONNECTOR)), {})
        self.assertEqual(
            self.findings(fine, (CONNECTOR, STRIP)),
            {"clearance": 1, "track_width": 2},
        )
