"""A 0.65 mm package needs its own gap, its own tracks and smaller vias."""

from __future__ import annotations

import importlib.util
import shutil
import unittest
from dataclasses import replace
from enum import StrEnum

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    CopperLayer,
    CopperPath,
    Courtyard,
    Endpoint,
    LandPattern,
    Net,
    NetRoute,
    PackageClearance,
    PackageRouting,
    Pad,
    Placement,
    Point,
    Product,
    RouteStage,
    RoutingPlan,
    Side,
)
from pcb.harness.base.pcbnew.design_rules import DesignRules, RuleArea
from pcb.harness.base.pcbnew.escape import EscapeAxis
from pcb.harness.base.pcbnew.rule_area_test import copper_findings

from .settings import RoutingSettings


class Pin(StrEnum):
    P1 = "1"
    P2 = "2"
    P3 = "3"
    P4 = "4"
    P5 = "5"
    P6 = "6"
    P7 = "7"
    P8 = "8"


class Nets(Net):
    N1 = "N1"
    N2 = "N2"
    N3 = "N3"
    N4 = "N4"
    N5 = "N5"
    N6 = "N6"
    N7 = "N7"
    N8 = "N8"


# Two vias side by side would touch, so every second pin gets a longer stub.
STAGGERED = tuple((str(pin), 2.4) for pin in tuple(Pin)[::2])
ROUTING = PackageRouting(
    clearance=PackageClearance(0.16, 0.2, 0.6),
    signal_mm=1.3,
    signal_axis=EscapeAxis.HORIZONTAL,
    signal_by_pin=STAGGERED,
)
# The TSSOP outline: 0.45 mm lands on a 0.65 mm pitch leave 0.20 mm between them.
TSSOP = ComponentDefinition(
    Product("TSSOP", "Maker", "TSSOP-8", "TSSOP-8", (6.4, 3, 1.2), "drawing"),
    Pin,
    Courtyard(7.8, 3.6),
    routing=ROUTING,
    land_pattern=LandPattern(
        Pin,
        tuple(
            Pad(pin, Point(-2.87, 0.975 - 0.65 * row), 1.5, 0.45)
            if row < 4
            else Pad(pin, Point(2.87, 0.65 * (row - 4) - 0.975), 1.5, 0.45)
            for row, pin in enumerate(Pin)
        ),
    ),
)
AROUND = RuleArea("Expander", (-8, -4, 8, 4), 0.2, 0.2, 0.6, 0.3)


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and shutil.which("kicad-cli"), "KiCad required"
)
class FinePitchTest(unittest.TestCase):
    def escaped(
        self,
        routing: PackageRouting = ROUTING,
        side: Side = Side.TOP,
        areas: tuple[RuleArea, ...] = (AROUND,),
        wide: tuple[Nets, ...] = (),
    ) -> Circuit[Nets]:
        """The package with every pin fanned out and nothing else connected."""
        from .run import route

        circuit = Circuit(Nets, outline=BoardOutline(30, 20))
        circuit.place(
            BoardComponent,
            reference="U1",
            definition=replace(TSSOP, routing=routing),
            placement=Placement(0, 0, side=side),
            purpose="fan-out",
            pins=dict(zip(Pin, Nets, strict=True)),
        )
        stage = RouteStage(
            nets=tuple(
                NetRoute(net, width_mm=0.4 if net in wide else 0.31) for net in Nets
            )
        )
        plan = RoutingPlan("U1", (), (), (stage,))
        route(circuit, plan, RoutingSettings(), areas)
        return circuit

    def test_every_pin_escapes_on_either_face(self) -> None:
        rules = DesignRules(RoutingSettings(), areas=(AROUND,))
        for side, layer in (
            (Side.TOP, CopperLayer.TOP),
            (Side.BOTTOM, CopperLayer.BOTTOM),
        ):
            circuit = self.escaped(side=side)
            with self.subTest(side=side):
                self.assertEqual(copper_findings(circuit, rules), {})
                self.assertEqual({trace.layer for trace in circuit.traces()}, {layer})
                self.assertEqual({trace.width_mm for trace in circuit.traces()}, {0.2})
                self.assertEqual(
                    {(via.diameter_mm, via.drill_mm) for via in circuit.vias()},
                    {(0.6, 0.3)},
                )
                self.assertEqual(len(circuit.vias()), len(Pin))

    def test_an_area_may_not_undercut_the_packages_gap(self) -> None:
        """The path search would follow the area where KiCad follows the package."""
        finer = replace(AROUND, clearance_mm=0.15)
        with self.assertRaisesRegex(ValueError, "0.15 mm at U1, .* needs 0.16 mm"):
            self.escaped(areas=(finer,))
        self.escaped(areas=(AROUND, replace(finer, name="Beside", area=(9, 5, 14, 9))))

    def test_a_deliberately_wide_net_leaves_the_package_wide(self) -> None:
        circuit = self.escaped(wide=(Nets.N2,))
        widths = {trace.net: trace.width_mm for trace in circuit.traces()}
        self.assertEqual(widths, {net: 0.4 if net is Nets.N2 else 0.2 for net in Nets})

    def test_a_path_widens_outside_the_package_to_what_holds_there(self) -> None:
        """0.2 mm copper may run on where an area allows it, and only there."""
        from .run import route

        rules = DesignRules(RoutingSettings())
        for side, x, layer in (
            (Side.TOP, -7, CopperLayer.TOP),
            (Side.BOTTOM, 7, CopperLayer.BOTTOM),
        ):
            way = CopperPath(
                Nets.N2, (Endpoint("U1", "2"), Point(x, 0.325)), layer, width_mm=0.2
            )
            plan = RoutingPlan("U1", (), (), (RouteStage(paths=(way,)),))
            for areas, widths in (((), {0.2, 0.31}), ((AROUND,), {0.2})):
                circuit = self.bare(ROUTING.clearance, side)
                route(circuit, plan, RoutingSettings(), areas)
                with self.subTest(side=side, areas=areas):
                    self.assertEqual(
                        {trace.width_mm for trace in circuit.traces()}, widths
                    )
                    self.assertEqual(
                        copper_findings(circuit, replace(rules, areas=areas)), {}
                    )

    def test_the_lands_themselves_need_the_packages_gap(self) -> None:
        """Without the package's rule KiCad rejects the bare land pattern."""
        rules = DesignRules(RoutingSettings())
        self.assertGreater(copper_findings(self.bare(None), rules)["clearance"], 0)
        self.assertEqual(copper_findings(self.bare(ROUTING.clearance), rules), {})

    @staticmethod
    def bare(
        clearance: PackageClearance | None, side: Side = Side.TOP
    ) -> Circuit[Nets]:
        circuit = Circuit(Nets, outline=BoardOutline(30, 20))
        circuit.place(
            BoardComponent,
            reference="U1",
            definition=replace(TSSOP, routing=PackageRouting(clearance=clearance)),
            placement=Placement(0, 0, side=side),
            purpose="lands only",
            pins=dict(zip(Pin, Nets, strict=True)),
        )
        return circuit

    def test_vias_in_one_row_are_rejected_by_name(self) -> None:
        with self.assertRaisesRegex(
            ValueError, r"escape via of U1/2 \(N2\) and escape \w+ of U1/1 \(N1\)"
        ):
            self.escaped(replace(ROUTING, signal_by_pin=()))

    def test_the_boards_own_vias_do_not_fit_between_the_stubs(self) -> None:
        with self.assertRaisesRegex(ValueError, "copper conflict: escape .* of U1/"):
            self.escaped(areas=())

    def test_an_area_around_the_package_cannot_thin_its_stubs(self) -> None:
        """KiCad lists the package's rule last, so its track width decides."""
        finer = replace(AROUND, track_width_mm=0.15)
        circuit = self.escaped(areas=(finer,))
        rules = DesignRules(RoutingSettings(), areas=(finer,))
        self.assertEqual(copper_findings(circuit, rules), {})


if __name__ == "__main__":
    unittest.main()
