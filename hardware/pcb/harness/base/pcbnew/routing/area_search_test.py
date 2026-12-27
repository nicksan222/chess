"""The path search must use a rule area's sizes inside it, and only there.

KiCad's own rule check judges the copper that comes out, so a disagreement
between the router and the written rules cannot go unnoticed.
"""

from __future__ import annotations

import importlib.util
import shutil
import unittest
from dataclasses import replace
from typing import cast

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    CopperLayer,
    CopperPath,
    NetRoute,
    Placement,
    Point,
    RouteStage,
    RoutingPlan,
)
from pcb.harness.base.pcbnew.design_rules import DesignRules, RuleArea
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board
from pcb.harness.base.pcbnew.rule_area_test import copper_findings

from .settings import RoutingSettings

SLIT = RuleArea("Slit", (-3, -2, 3, 2), 0.2, 0.2, 0.6, 0.3)


def facing_pads(*obstacles: CopperPath) -> tuple[Circuit[Nets], RoutingPlan]:
    """Two power pads 18 mm apart on y = 0, with ground copper in between."""
    circuit = Circuit(Nets, outline=BoardOutline(40, 20))
    part = cast(BoardComponent[Pin], sample_board().components()[0])
    for reference, placement in (
        ("U1", Placement(-10, 0, 180)),
        ("U2", Placement(10, 0)),
    ):
        circuit.place(
            BoardComponent,
            reference=reference,
            definition=part.definition,
            placement=placement,
            purpose="one end of the signal",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
    signal = NetRoute(
        Nets.POWER, (CopperLayer.TOP,), allow_vias=False, prune_unused_vias=True
    )
    stage = RouteStage(paths=obstacles, nets=(signal,))
    return circuit, RoutingPlan("U1", (), (), (stage,))


def wall(*heights: float) -> tuple[CopperPath, ...]:
    """A ground wall across the way with a 0.66 mm slit.

    A 0.2 mm track with 0.2 mm gaps fits through; the board's 0.31 mm track with
    0.3 mm gaps does not. ``heights`` cut each half of the wall into pieces.
    """
    return tuple(
        CopperPath(
            Nets.GROUND, tuple(Point(0, side * y) for y in (9.3, *heights, 0.485))
        )
        for side in (-1, 1)
    )


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class AreaSearchTest(unittest.TestCase):
    def routed(
        self, *obstacles: CopperPath, areas: tuple[RuleArea, ...]
    ) -> Circuit[Nets]:
        from .run import route

        circuit, plan = facing_pads(*obstacles)
        route(circuit, plan, RoutingSettings(), areas)
        return circuit

    @unittest.skipUnless(shutil.which("kicad-cli"), "KiCad CLI required")
    def test_fine_copper_starts_and_ends_with_the_area(self) -> None:
        circuit = self.routed(*wall(1), areas=(SLIT,))
        signal = [trace for trace in circuit.traces() if trace.net is Nets.POWER]
        for trace in signal:
            inside = all(
                abs(point.x_mm) <= 2.89 and abs(point.y_mm) <= 1.89
                for point in (trace.start, trace.end)
            )
            self.assertAlmostEqual(trace.width_mm, 0.2 if inside else 0.31)
        self.assertEqual({round(trace.width_mm, 2) for trace in signal}, {0.2, 0.31})
        rules = DesignRules(RoutingSettings(), areas=(SLIT,))
        self.assertEqual(copper_findings(circuit, rules), {})
        self.assertEqual(
            set(copper_findings(circuit, replace(rules, areas=()))),
            {"clearance", "track_width"},
        )

    def test_no_track_fits_without_an_area_at_the_slit(self) -> None:
        for areas in ((), (replace(SLIT, area=(4, -2, 8, 2)),)):
            with (
                self.subTest(areas=areas),
                self.assertRaisesRegex(RuntimeError, r"no route for \+3V3"),
            ):
                self.routed(*wall(1), areas=areas)

    def test_a_wall_that_leaves_the_area_keeps_the_boards_gap(self) -> None:
        """KiCad gives the small gap only if both items lie wholly inside."""
        with self.assertRaisesRegex(RuntimeError, "no route"):
            self.routed(*wall(), areas=(SLIT,))

    @unittest.skipUnless(shutil.which("kicad-cli"), "KiCad CLI required")
    def test_a_track_leaves_the_area_where_the_boards_gap_is_free(self) -> None:
        """The first wide piece starts inside, so it must clear the copper there.

        A lane leads from the slit towards the border. Where it ends 0.45 mm before
        the border, only a narrow track fits between its ends and the border.
        """

        def lane(end: float) -> tuple[CopperPath, ...]:
            return tuple(
                CopperPath(Nets.GROUND, (Point(0, y), Point(end, y)))
                for y in (-0.485, 0.485)
            )

        circuit = self.routed(*wall(1), *lane(2.3), areas=(SLIT,))
        rules = DesignRules(RoutingSettings(), areas=(SLIT,))
        self.assertEqual(copper_findings(circuit, rules), {})
        with self.assertRaisesRegex(RuntimeError, "no route"):
            self.routed(*wall(1), *lane(2.55), areas=(SLIT,))

    @unittest.skipUnless(shutil.which("kicad-cli"), "KiCad CLI required")
    def test_a_track_keeps_its_gap_between_two_cells(self) -> None:
        """A track end half way between two cells is nearer to the copper that
        joins them than to either cell."""
        fine = replace(SLIT, track_width_mm=0.15, clearance_mm=0.15)
        tip = CopperPath(
            Nets.GROUND, (Point(0.125, 1.5), Point(0.125, 0.296)), width_mm=0.15
        )
        circuit = self.routed(tip, areas=(fine,))
        rules = DesignRules(RoutingSettings(), process_clearance_mm=0.15, areas=(fine,))
        self.assertEqual(copper_findings(circuit, rules), {})

    @staticmethod
    def change_layer(areas: tuple[RuleArea, ...]) -> list[tuple[float, float]]:
        """Go from the top to the bottom between two tracks 1.1 mm apart.

        Returns the diameter and drill of the vias that the route placed.
        """
        import pcbnew

        from ..render.board import render_board
        from ..render.units import native_point
        from .copper import add_trace
        from .paths import apply_route, find_route
        from .rules import CopperRules

        outline = BoardOutline(20, 10)
        board = render_board(sample_board())
        signal, ground = board.FindNet("+3V3"), board.FindNet("GND")
        assert signal is not None and ground is not None
        for y in (-2.35, -3.65):
            left, right = (native_point(Point(x, y), outline) for x in (-7, 7))
            add_trace(board, ground, left, right, width=0.2)
        start, end = (native_point(Point(x, -3), outline) for x in (-3, 3))
        rules = CopperRules.on_page(RoutingSettings(), areas, outline)
        route = find_route(
            board,
            signal,
            start,
            end,
            preferred_layer_index=0,
            required_end_layer_index=1,
            routing_bounds_mm=(6, 7.7, 14, 8.3),
            rules=rules,
        )
        apply_route(board, signal, start, end, route, rules=rules)
        return [
            (
                pcbnew.ToMM(track.GetWidth(pcbnew.F_Cu)),
                pcbnew.ToMM(track.GetDrillValue()),
            )
            for track in board.GetTracks()
            if isinstance(track, pcbnew.PCB_VIA)
        ]

    def test_a_layer_change_uses_the_vias_of_the_area(self) -> None:
        beside = replace(SLIT, area=(-8, -4, 8, -2))
        self.assertEqual(self.change_layer((beside,)), [(0.6, 0.3)])
        with self.assertRaisesRegex(RuntimeError, "no route"):
            self.change_layer(())


if __name__ == "__main__":
    unittest.main()
