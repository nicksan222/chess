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
    NetRoute,
    PackageRouting,
    Pad,
    PadKind,
    PinLaunch,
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
TWIN = variant(
    "TWIN",
    Pad(Pin.A, Point(-1, -0.8), 1, 1),
    Pad(Pin.A, Point(-1, 0.8), 1, 1, number="1b"),
    Pad(Pin.B, Point(1, 0), 1, 1),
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

        route(circuit, RoutingPlan("U1", (), (), (stage,)), RoutingSettings())

    def missing_joins(self, circuit: Circuit[Nets]) -> int:
        """KiCad's own count of the pads that copper does not reach yet."""
        from pcb.harness.base.pcbnew.render.board import render_board

        board = render_board(circuit)
        board.BuildConnectivity()
        return board.GetConnectivity().GetUnconnectedCount(False)

    def test_signals_join_parts_on_any_pair_of_faces(self) -> None:
        routes = RouteStage(nets=(NetRoute(Nets.GROUND), NetRoute(Nets.POWER)))
        for first in Side:
            for second in Side:
                circuit = two_parts(first, second)
                with self.subTest(first=first, second=second):
                    self.assertEqual(self.missing_joins(circuit), 2)
                    self.routed(circuit, routes)
                    self.assertEqual(self.missing_joins(circuit), 0)

    def test_power_stubs_run_on_the_face_of_their_part(self) -> None:
        from .run import route
        from .settings import RoutingSettings

        for vias in (1, 3):
            fanned = replace(SAMPLE, routing=PackageRouting(power_via_count=vias))
            circuit = two_parts(Side.TOP, Side.BOTTOM, left=fanned, right=fanned)
            with self.subTest(vias=vias):
                route(
                    circuit,
                    RoutingPlan("U1", (Nets.GROUND,), (), ()),
                    RoutingSettings(),
                )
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

    def test_a_link_between_faces_changes_layer_on_the_way(self) -> None:
        link = DirectLink(Nets.GROUND, Endpoint("U1", "2"), Endpoint("U2", "2"))
        circuit = two_parts(Side.TOP, Side.BOTTOM)
        self.routed(circuit, RouteStage(links=(link,)))
        self.assertGreater(len(circuit.vias()), 0)
        self.assertEqual(self.missing_joins(circuit), 1)

    def test_a_connector_launch_ends_on_the_receivers_face(self) -> None:
        launch = PinLaunch("U1", (CopperLayer.TOP, CopperLayer.BOTTOM))
        for layers in (
            (CopperLayer.TOP, CopperLayer.BOTTOM),
            # The top alone cannot reach the receiver, so the fallback must.
            (CopperLayer.TOP,),
        ):
            circuit = two_parts(Side.TOP, Side.BOTTOM, left=DRILLED)
            with self.subTest(layers=layers):
                self.routed(
                    circuit,
                    RouteStage(
                        nets=(NetRoute(Nets.POWER, layers=layers, launch=launch),)
                    ),
                )
                self.assertEqual(self.missing_joins(circuit), 1)

    def test_twin_lands_of_a_bottom_receiver_are_joined_on_its_face(self) -> None:
        """The two lands of one pin must meet where they are, not on the top."""
        circuit = two_parts(Side.TOP, Side.BOTTOM, left=DRILLED, right=TWIN)
        launch = PinLaunch("U1", (CopperLayer.BOTTOM,))
        route = NetRoute(
            Nets.POWER, (CopperLayer.INNER_1, CopperLayer.BOTTOM), launch=launch
        )
        self.routed(circuit, RouteStage(nets=(route,)))
        self.assertEqual(self.missing_joins(circuit), 1)

    def test_an_exact_path_cannot_pass_a_pad_on_the_other_face(self) -> None:
        circuit = two_parts(Side.BOTTOM, Side.BOTTOM)
        path = CopperPath(Nets.POWER, (Endpoint("U1", "1"), Endpoint("U2", "1")))
        with self.assertRaisesRegex(ValueError, "U1/1: path on top .* pad"):
            self.routed(circuit, RouteStage(paths=(path,)))
