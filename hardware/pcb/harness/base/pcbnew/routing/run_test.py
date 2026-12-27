"""Package copper follows real instances and obeys their existing pin maps."""

import importlib.util
import unittest
from dataclasses import replace
from typing import cast

from pcb.harness import (
    BoardComponent,
    Circuit,
    CopperLayer,
    CopperPath,
    DirectLink,
    Endpoint,
    Net,
    PackagePath,
    PackageRouting,
    Placement,
    Point,
    RouteStage,
    RoutingPlan,
    Side,
)
from pcb.harness.base.pcbnew.design_rules import RuleArea
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class RoutingPlanTest(unittest.TestCase):
    def fixture(self, side: Side = Side.TOP) -> Circuit[Nets]:
        sample = sample_board()
        part = cast(BoardComponent[Pin], sample.components()[0])
        definition = replace(
            part.definition,
            routing=PackageRouting(
                paths=(
                    PackagePath(Pin.A, (Point(-1, 0), Point(-3, 0)), 0.31, via=True),
                ),
                ports=(("signal", Point(-3, 0)),),
            ),
        )
        circuit = Circuit(Nets, outline=sample.outline)
        for reference, placement in (
            ("First", Placement(-4, 0)),
            ("Second", Placement(4, 0, 90, side)),
        ):
            circuit.place(
                BoardComponent,
                reference=reference,
                definition=definition,
                placement=placement,
                purpose="independent package escape",
                pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
            )
        return circuit

    def test_package_copper_follows_each_instances_rotation(self) -> None:
        from .run import route
        from .settings import RoutingSettings

        circuit = self.fixture()
        route(circuit, RoutingPlan(), RoutingSettings())
        self.assertEqual(len(circuit.traces()), 2)
        self.assertEqual(len(circuit.vias()), 2)
        first, second = (
            cast(BoardComponent[Pin], part) for part in circuit.components()
        )
        self.assertEqual(first.port("signal"), Point(-7, 0))
        self.assertAlmostEqual(second.port("signal").x_mm, 4)
        self.assertAlmostEqual(second.port("signal").y_mm, -3)
        endpoints = {
            (round(trace.end.x_mm, 6), round(trace.end.y_mm, 6))
            for trace in circuit.traces()
        }
        self.assertEqual(endpoints, {(-7, 0), (4, -3)})
        self.assertTrue(all(trace.net is Nets.POWER for trace in circuit.traces()))

    def test_package_copper_runs_on_the_face_of_its_part(self) -> None:
        from .run import route
        from .settings import RoutingSettings

        circuit = self.fixture(Side.BOTTOM)
        route(circuit, RoutingPlan(), RoutingSettings())
        self.assertEqual(
            {(trace.start.x_mm > 0, trace.layer) for trace in circuit.traces()},
            {(False, CopperLayer.TOP), (True, CopperLayer.BOTTOM)},
        )

    def test_a_package_via_takes_the_sizes_of_its_area(self) -> None:
        from .run import route
        from .settings import RoutingSettings

        circuit = self.fixture()
        area = RuleArea("Around", (1, -5, 7, 5), 0.2, 0.2, 0.6, 0.3)
        route(circuit, RoutingPlan(), RoutingSettings(), (area,))
        self.assertEqual(
            {
                via.center.x_mm > 0: (via.diameter_mm, via.drill_mm)
                for via in circuit.vias()
            },
            {False: (0.9, 0.4), True: (0.6, 0.3)},
        )

    def test_invalid_wiring_leaves_circuit_copper_untouched(self) -> None:
        from .run import route
        from .settings import RoutingSettings

        circuit = self.fixture()
        invalid = CopperPath(
            Nets.POWER, (Endpoint("First", "1"), Endpoint("Second", "2"))
        )
        with self.assertRaisesRegex(ValueError, "pin's net"):
            route(
                circuit,
                RoutingPlan(stages=(RouteStage(paths=(invalid,)),)),
                RoutingSettings(),
            )
        self.assertEqual(circuit.traces(), ())
        self.assertEqual(circuit.vias(), ())

    def test_a_link_that_does_not_fit_its_pins_is_rejected_by_name(self) -> None:
        from .run import route
        from .settings import RoutingSettings

        class OtherNet(Net):
            POWER = "+3V3"

        ends = Endpoint("First", "1"), Endpoint("Second", "1")
        for net, reason in (
            (OtherNet.POWER, "circuit's net enum"),
            (Nets.GROUND, "cannot change a pin's net"),
            (Nets.POWER, "pads at the same height"),
        ):
            plan = RoutingPlan(stages=(RouteStage(links=(DirectLink(net, *ends),)),))
            with (
                self.subTest(reason),
                self.assertRaisesRegex(
                    ValueError, f"from First/1 to Second/1 .*{reason}"
                ),
            ):
                route(self.fixture(), plan, RoutingSettings())

    def test_a_part_without_supply_vias_must_be_in_the_circuit(self) -> None:
        from .run import route
        from .settings import RoutingSettings

        plan = RoutingPlan((Nets.POWER,), power_exclusions=("Third",))
        with self.assertRaisesRegex(ValueError, "components from this circuit"):
            route(self.fixture(), plan, RoutingSettings())

    def test_package_stubs_start_on_native_pads_on_either_board_face(self) -> None:
        import pcbnew

        from ..render.board import render_board
        from .run import route
        from .settings import RoutingSettings

        for side in Side:
            with self.subTest(side=side):
                circuit = self.fixture(side)
                route(circuit, RoutingPlan(), RoutingSettings())
                native = render_board(circuit)
                footprint = native.FindFootprintByReference("Second")
                assert footprint is not None
                pad = next(pad for pad in footprint.Pads() if pad.GetNumber() == "1")
                starts = {
                    (track.GetStart().x, track.GetStart().y)
                    for track in native.GetTracks()
                    if not isinstance(track, pcbnew.PCB_VIA)
                }
                self.assertIn((pad.GetPosition().x, pad.GetPosition().y), starts)
