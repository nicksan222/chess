"""Copper for a part on the bottom face must start on the bottom face."""

from __future__ import annotations

import importlib.util
import unittest
from dataclasses import replace
from typing import cast

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    CopperLayer,
    CopperPath,
    DirectLink,
    Endpoint,
    LandPattern,
    PackageRouting,
    Pad,
    PadKind,
    PasteOpening,
    Placement,
    Point,
    RouteStage,
    RoutingPlan,
    Side,
)
from pcb.harness.base.pcbnew.layout import BoardLayout
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board

SAMPLE = cast(BoardComponent[Pin], sample_board().components()[0]).definition


def variant(key: str, *pads: Pad[Pin]) -> ComponentDefinition[Pin]:
    """The sample part with another land pattern."""
    return replace(
        SAMPLE,
        product=replace(SAMPLE.product, key=key, part_number=key),
        land_pattern=LandPattern(Pin, pads),
    )


DRILLED = variant(
    "DRILLED",
    *(
        Pad(pin, Point(x, 0), 1.4, 1.4, kind=PadKind.THROUGH_HOLE, drill_mm=0.8)
        for pin, x in ((Pin.A, -1.1), (Pin.B, 1.1))
    ),
)


def two_parts(
    first: Side,
    second: Side,
    *,
    left: ComponentDefinition[Pin] = SAMPLE,
    right: ComponentDefinition[Pin] = SAMPLE,
) -> Circuit[Nets]:
    """Two parts in one row with their ground pads facing each other."""
    circuit = Circuit(Nets, outline=BoardOutline(30, 14))
    circuit.layout = BoardLayout(copper_layers=4)
    for reference, x, side, definition in (
        ("U1", -6, first, left),
        ("U2", 6, second, right),
    ):
        # Pin 2 is on the right, and turning a part over mirrors it.
        turned = (x > 0) is (side is Side.TOP)
        circuit.place(
            BoardComponent,
            reference=reference,
            definition=definition,
            placement=Placement(x, 0, 180 if turned else 0, side),
            purpose="fan-out fixture",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
    return circuit


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class BottomSideTest(unittest.TestCase):
    def routed(self, circuit: Circuit[Nets], stage: RouteStage) -> None:
        from .run import route
        from .settings import RoutingSettings

        route(circuit, RoutingPlan(stages=(stage,)), RoutingSettings())

    def missing_joins(self, circuit: Circuit[Nets]) -> int:
        """KiCad's own count of the pads that copper does not reach yet."""
        from pcb.harness.base.pcbnew.render.board import render_board

        board = render_board(circuit)
        board.BuildConnectivity()
        return board.GetConnectivity().GetUnconnectedCount(False)

    def test_power_stubs_run_on_the_face_of_their_part(self) -> None:
        from .run import route
        from .settings import RoutingSettings

        for vias in (1, 3):
            fanned = replace(SAMPLE, routing=PackageRouting(power_via_count=vias))
            circuit = two_parts(Side.TOP, Side.BOTTOM, left=fanned, right=fanned)
            with self.subTest(vias=vias):
                route(circuit, RoutingPlan((Nets.GROUND,)), RoutingSettings())
                self.assertEqual(
                    {(trace.start.x_mm > 0, trace.layer) for trace in circuit.traces()},
                    {(False, CopperLayer.TOP), (True, CopperLayer.BOTTOM)},
                )
                self.assertEqual(len(circuit.vias()), 2 * vias)

    def test_a_direct_link_uses_the_face_both_pads_share(self) -> None:
        link = DirectLink(Nets.GROUND, Endpoint("U1", "2"), Endpoint("U2", "2"))
        for first, left in ((Side.BOTTOM, SAMPLE), (Side.TOP, DRILLED)):
            circuit = two_parts(first, Side.BOTTOM, left=left)
            with self.subTest(left=left.product.key):
                self.routed(circuit, RouteStage(links=(link,)))
                (trace,) = circuit.traces()
                self.assertIs(trace.layer, CopperLayer.BOTTOM)
                self.assertEqual(self.missing_joins(circuit), 1)

    def test_paste_openings_are_no_pads_to_route_to(self) -> None:
        from .run import route
        from .settings import RoutingSettings

        pieces = (
            PasteOpening(Point(0, 0.2), 0.4, 0.2),
            PasteOpening(Point(0, -0.2), 0.4, 0.2),
        )
        part = variant(
            "PASTE_IN_PIECES",
            Pad(Pin.A, Point(-1, 0), 0.8, 0.8, paste_openings=pieces),
            Pad(Pin.B, Point(1, 0), 0.8, 0.8, paste_openings=pieces),
        )
        circuit = two_parts(Side.TOP, Side.BOTTOM, left=part, right=part)
        route(circuit, RoutingPlan((Nets.GROUND,)), RoutingSettings())
        self.assertEqual(len(circuit.vias()), 2)
        self.assertEqual({via.net for via in circuit.vias()}, {Nets.GROUND})

    def test_a_direct_link_cannot_change_the_face(self) -> None:
        link = DirectLink(Nets.GROUND, Endpoint("U1", "2"), Endpoint("U2", "2"))
        circuit = two_parts(Side.TOP, Side.BOTTOM)
        with self.assertRaisesRegex(ValueError, "from U1/2 to U2/2 .* same face"):
            self.routed(circuit, RouteStage(links=(link,)))

    def test_an_exact_path_cannot_pass_a_pad_on_the_other_face(self) -> None:
        circuit = two_parts(Side.BOTTOM, Side.BOTTOM)
        path = CopperPath(Nets.POWER, (Endpoint("U1", "1"), Endpoint("U2", "1")))
        with self.assertRaisesRegex(ValueError, "U1/1: path on top .* pad"):
            self.routed(circuit, RouteStage(paths=(path,)))
