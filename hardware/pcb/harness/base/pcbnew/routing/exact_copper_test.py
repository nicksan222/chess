"""Exact copper that meets other copper must fail, naming both items."""

from __future__ import annotations

import importlib.util
import shutil
import unittest
from dataclasses import replace
from typing import TYPE_CHECKING, cast

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    CopperLayer,
    CopperPath,
    DirectLink,
    Endpoint,
    Net,
    NetRoute,
    PackageClearance,
    PackageRouting,
    PinLaunch,
    Placement,
    Point,
    RouteStage,
    RoutingPlan,
    Side,
    Trace,
)
from pcb.harness.base.pcbnew.design_rules import DesignRules, RuleArea
from pcb.harness.base.pcbnew.layout import MountingHole
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board
from pcb.harness.base.pcbnew.rule_area_test import copper_findings

from .bottom_side_test import DRILLED, two_parts
from .settings import RoutingSettings

if TYPE_CHECKING:
    from .engine import RoutingContext

SAMPLE = cast(BoardComponent[Pin], sample_board().components()[0]).definition
FINE = replace(
    SAMPLE, routing=PackageRouting(clearance=PackageClearance(0.16, 0.2, 0.6))
)


def level(
    net: Nets,
    span: tuple[float, float],
    y: float,
    width: float = 0.31,
    layer: CopperLayer = CopperLayer.TOP,
) -> Trace[Nets]:
    """A track along X."""
    return Trace(net, Point(span[0], y), Point(span[1], y), layer, width)


def board(
    *placements: Placement, definition: ComponentDefinition[Pin] = SAMPLE
) -> Circuit[Nets]:
    """Parts with a power pad at -1 mm and a ground pad at +1 mm."""
    circuit = Circuit(Nets, outline=BoardOutline(40, 20))
    for index, placement in enumerate(placements, 1):
        circuit.place(
            BoardComponent,
            reference=f"U{index}",
            definition=definition,
            placement=placement,
            purpose="conflict fixture",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
    return circuit


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class ExactCopperTest(unittest.TestCase):
    def context(
        self, circuit: Circuit[Nets], areas: tuple[RuleArea, ...] = ()
    ) -> RoutingContext:
        from pcb.harness.base.pcbnew.render.board import render_board

        from .engine import RoutingScope, context

        return context(
            cast(Circuit[Net], circuit),
            render_board(circuit),
            RoutingSettings(),
            RoutingScope("U1", frozenset(), frozenset(), areas),
        )

    def lay(self, ctx: RoutingContext, track: Trace[Nets]) -> None:
        from ..render.route import LAYER_IDS
        from ..render.units import native_point

        ctx.copper.trace(
            "test track",
            ctx.nets_by_name[track.net.label],
            native_point(track.start, ctx.outline),
            native_point(track.end, ctx.outline),
            layer=LAYER_IDS[track.layer],
            width=track.width_mm,
        )

    def test_a_track_must_keep_the_gap_to_a_foreign_pad(self) -> None:
        ctx = self.context(board(Placement(0, 0)))
        # The ground pad ends at y = 0.5; half a track is 0.155 mm wide.
        self.lay(ctx, level(Nets.POWER, (0, 3), 0.96))
        with self.assertRaisesRegex(
            ValueError,
            r"test track \(\+3V3\) and U1/2 pad \(GND\) are 0.295 mm apart "
            r"at \(0.00, 0.95\), 0.3 mm needed",
        ):
            self.lay(ctx, level(Nets.POWER, (0, 3), 0.95))

    def test_a_rejected_track_is_not_on_the_board(self) -> None:
        ctx = self.context(board(Placement(0, 0)))
        with self.assertRaises(ValueError):
            self.lay(ctx, level(Nets.POWER, (-1, 3), 0))
        self.assertEqual(list(ctx.board.GetTracks()), [])

    def test_the_same_net_and_the_other_face_are_no_conflict(self) -> None:
        ctx = self.context(board(Placement(0, 0)))
        self.lay(ctx, level(Nets.GROUND, (1, 3), 0))
        self.lay(ctx, level(Nets.POWER, (1, 3), 0, layer=CopperLayer.BOTTOM))

    def test_a_fine_pitch_package_brings_its_own_gap_on_its_face(self) -> None:
        for side, layer in (
            (Side.TOP, CopperLayer.TOP),
            (Side.BOTTOM, CopperLayer.BOTTOM),
        ):
            ctx = self.context(board(Placement(0, 0, side=side), definition=FINE))
            net = Nets.POWER if side is Side.TOP else Nets.GROUND
            with self.subTest(side=side):
                self.lay(ctx, level(net, (0, 3), 0.77, 0.2, layer))
                with self.assertRaisesRegex(ValueError, "0.16 mm needed"):
                    self.lay(ctx, level(net, (0, 3), 0.75, 0.2, layer))

    def test_a_fine_pitch_package_leaves_the_other_face_alone(self) -> None:
        ctx = self.context(board(Placement(0, 0), definition=FINE))
        self.lay(ctx, level(Nets.POWER, (0, 3), 0, 0.2, CopperLayer.BOTTOM))
        with self.assertRaisesRegex(ValueError, "0.3 mm needed"):
            self.lay(ctx, level(Nets.GROUND, (0, 3), 0.4, 0.2, CopperLayer.BOTTOM))

    def test_the_package_gap_ends_at_its_courtyard(self) -> None:
        ctx = self.context(board(Placement(0, 0), definition=FINE))
        self.lay(ctx, level(Nets.POWER, (4, 8), 0, 0.2))
        with self.assertRaisesRegex(ValueError, "0.3 mm needed"):
            self.lay(ctx, level(Nets.GROUND, (4, 8), 0.4, 0.2))

    @unittest.skipUnless(shutil.which("kicad-cli"), "KiCad CLI required")
    def test_between_two_fine_packages_the_later_rule_decides_as_in_kicad(self) -> None:
        """Two tracks 0.21 mm apart that reach into both courtyards."""
        tracks = (
            level(Nets.POWER, (1, 2.15), 1.2, 0.2),
            level(Nets.GROUND, (1, 2.15), 0.79, 0.2),
        )
        for gaps in ((0.25, 0.16), (0.16, 0.25)):
            circuit = Circuit(Nets, outline=BoardOutline(40, 20))
            for index, gap in enumerate(gaps):
                circuit.place(
                    BoardComponent,
                    reference=f"U{index + 1}",
                    definition=replace(
                        SAMPLE,
                        product=replace(SAMPLE.product, part_number=f"Fine {index}"),
                        routing=PackageRouting(
                            clearance=PackageClearance(gap, 0.2, 0.6)
                        ),
                    ),
                    placement=Placement(4 * index, 0),
                    purpose="neighbouring fine-pitch parts",
                    pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
                )
            ctx = self.context(circuit)
            self.lay(ctx, tracks[0])
            with self.subTest(gaps=gaps):
                if gaps[-1] > 0.21:
                    with self.assertRaisesRegex(ValueError, "0.25 mm needed"):
                        self.lay(ctx, tracks[1])
                else:
                    self.lay(ctx, tracks[1])
                for track in tracks:
                    circuit.trace(track)
                self.assertEqual(
                    copper_findings(circuit, DesignRules(RoutingSettings())),
                    {"clearance": 1} if gaps[-1] > 0.21 else {},
                )

    def test_an_area_relaxes_the_gap_only_for_copper_inside_it(self) -> None:
        area = RuleArea("Strip", (5, -5, 15, 5), 0.2, 0.2, 0.6, 0.3)
        ctx = self.context(board(Placement(0, 0)), (area,))
        self.lay(ctx, level(Nets.POWER, (6, 12), 0, 0.2))
        self.lay(ctx, level(Nets.GROUND, (6, 12), 0.4, 0.2))
        with self.assertRaisesRegex(ValueError, "0.3 mm needed"):
            self.lay(ctx, level(Nets.GROUND, (4, 12), -0.4, 0.2))

    def test_a_bare_hole_is_an_obstacle_on_every_layer(self) -> None:
        circuit = board(Placement(0, 0))
        circuit.layout = replace(
            circuit.layout, holes=(MountingHole("H1", Point(10, 0), 3),)
        )
        ctx = self.context(circuit)
        with self.assertRaisesRegex(ValueError, "test track .* and H1 hole"):
            self.lay(ctx, level(Nets.GROUND, (8, 12), 1.8, layer=CopperLayer.BOTTOM))


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class EscapeConflictTest(unittest.TestCase):
    """The same check seen from a whole routing plan."""

    def routed(self, circuit: Circuit[Nets], plan: RoutingPlan) -> None:
        from .run import route

        route(circuit, plan, RoutingSettings())

    def test_two_power_vias_that_meet_are_both_named(self) -> None:
        # The vias end up 0.1 mm apart; each stub is clear of the other via.
        circuit = board(Placement(0, 0), Placement(5.3, 0))
        rails = RoutingPlan("U1", (Nets.POWER, Nets.GROUND), (), ())
        with self.assertRaisesRegex(
            ValueError,
            r"power via of U1/2 \(GND\) and power via of U2/1 \(\+3V3\) are 0.100 mm",
        ):
            self.routed(circuit, rails)
        self.assertEqual(circuit.traces(), ())

    def test_two_signal_escapes_that_meet_are_both_named(self) -> None:
        circuit = board(Placement(0, 0), Placement(6.6, 0))
        nets = tuple(NetRoute(net, reserve_group=True) for net in Nets)
        with self.assertRaisesRegex(
            ValueError,
            r"escape \w+ of U1/2 \(GND\) and escape \w+ of U2/1 \(\+3V3\)",
        ):
            self.routed(circuit, RoutingPlan("U1", (), (), (RouteStage(nets=nets),)))

    def test_a_declared_path_across_a_stub_names_the_stub(self) -> None:
        circuit = board(Placement(0, 0))
        crossing = CopperPath(Nets.POWER, (Point(1.6, -3), Point(1.6, 3)))
        with self.assertRaisesRegex(
            ValueError, r"declared path \(\+3V3\) and power stub of U1/2 \(GND\)"
        ):
            self.routed(
                circuit,
                RoutingPlan("U1", (Nets.GROUND,), (), (RouteStage(paths=(crossing,)),)),
            )

    def test_an_optional_via_conflicts_only_if_it_stays(self) -> None:
        """An escape via stands too close to a path, but a route on top drops it."""
        for layers, conflict in (
            ((CopperLayer.TOP,), False),
            ((CopperLayer.BOTTOM,), True),
        ):
            circuit = board(Placement(0, 0), Placement(12, 0, 180))
            nets = (NetRoute(Nets.GROUND, layers, prune_unused_vias=True),)
            stage = RouteStage(
                paths=(
                    CopperPath(
                        Nets.POWER,
                        (Point(3.7, 0), Point(3.7, 3)),
                        CopperLayer.BOTTOM,
                    ),
                ),
                nets=nets,
            )
            with self.subTest(layers=layers):
                plan = RoutingPlan("U1", (), (), (stage,))
                if conflict:
                    with self.assertRaisesRegex(
                        ValueError, r"escape via of U1/2 .* declared path"
                    ):
                        self.routed(circuit, plan)
                else:
                    self.routed(circuit, plan)
                    self.assertEqual(circuit.vias(), ())

    def test_a_row_of_power_vias_takes_the_sizes_of_its_area(self) -> None:
        from .run import route

        fanned = replace(SAMPLE, routing=PackageRouting(power_via_count=3))
        area = RuleArea("Around", (-8, -6, 8, 6), 0.2, 0.2, 0.6, 0.3)
        for areas, sizes in (((), (0.9, 0.4)), ((area,), (0.6, 0.3))):
            circuit = board(Placement(0, 0), definition=fanned)
            plan = RoutingPlan("U1", (Nets.GROUND,), (), ())
            route(circuit, plan, RoutingSettings(), areas)
            with self.subTest(areas=areas):
                self.assertEqual(
                    [(via.diameter_mm, via.drill_mm) for via in circuit.vias()],
                    [sizes] * 3,
                )

    def test_a_direct_link_takes_the_width_of_its_area(self) -> None:
        from .run import route

        link = DirectLink(Nets.GROUND, Endpoint("U1", "2"), Endpoint("U2", "2"))
        plan = RoutingPlan("U1", (), (), (RouteStage(links=(link,)),))
        area = RuleArea("Around", (-9, -3, 9, 3), 0.2, 0.2, 0.6, 0.3)
        for areas, width in (((), 0.31), ((area,), 0.2)):
            circuit = two_parts(Side.TOP, Side.TOP)
            route(circuit, plan, RoutingSettings(), areas)
            with self.subTest(areas=areas):
                self.assertEqual(
                    [track.width_mm for track in circuit.traces()], [width]
                )

    def test_two_optional_vias_conflict_only_if_both_stay(self) -> None:
        """Each part's escape via ends 0.1 mm from the other's; one of them goes."""
        for layers, conflict in (
            ((CopperLayer.TOP, CopperLayer.BOTTOM), False),
            ((CopperLayer.BOTTOM, CopperLayer.BOTTOM), True),
        ):
            circuit = board(Placement(-5, 0), Placement(2, 0))
            nets = tuple(
                NetRoute(net, (layer,), prune_unused_vias=True, reserve_group=True)
                for net, layer in zip((Nets.GROUND, Nets.POWER), layers, strict=True)
            )
            plan = RoutingPlan("U1", (), (), (RouteStage(nets=nets),))
            with self.subTest(layers=layers):
                if conflict:
                    with self.assertRaisesRegex(ValueError, "escape via .* escape via"):
                        self.routed(circuit, plan)
                else:
                    self.routed(circuit, plan)

    def test_a_declared_path_across_an_earlier_route_names_it(self) -> None:
        """A path search lays its copper on its own; later stages must see it."""
        circuit = board(Placement(-8, 0), Placement(8, 0, 180))
        crossing = CopperPath(Nets.POWER, (Point(0, -3), Point(0, 3)))
        plan = RoutingPlan(
            "U1",
            (),
            (),
            (
                RouteStage(nets=(NetRoute(Nets.GROUND, (CopperLayer.TOP,)),)),
                RouteStage(paths=(crossing,)),
            ),
        )
        with self.assertRaisesRegex(
            ValueError, r"declared path \(\+3V3\) and routed track \(GND\)"
        ):
            self.routed(circuit, plan)

    def test_a_connector_launch_across_a_path_names_the_launch(self) -> None:
        """The launch leaves its pin on a fixed line; only what follows is searched."""
        circuit = two_parts(Side.TOP, Side.BOTTOM, left=DRILLED)
        across = CopperPath(
            Nets.GROUND, (Point(-10, 3), Point(-6, 3)), CopperLayer.BOTTOM
        )
        launched = NetRoute(
            Nets.POWER,
            # The top cannot reach the receiver, which forces the fallback.
            (CopperLayer.TOP,),
            launch=PinLaunch("U1", (CopperLayer.BOTTOM,)),
        )
        stage = RouteStage(paths=(across,), nets=(launched,))
        with self.assertRaisesRegex(
            ValueError, r"launch of U1/1 \(\+3V3\) and declared path \(GND\)"
        ):
            self.routed(circuit, RoutingPlan("U1", (), (), (stage,)))

    def test_a_path_from_a_pin_may_not_touch_its_neighbour(self) -> None:
        circuit = board(Placement(0, 0))
        across = CopperPath(Nets.POWER, (Endpoint("U1", "1"), Point(5, 0)))
        with self.assertRaisesRegex(ValueError, "U1/2 pad"):
            self.routed(
                circuit, RoutingPlan("U1", (), (), (RouteStage(paths=(across,)),))
            )
