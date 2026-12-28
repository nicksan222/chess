"""Check that declared copper respects edges, openings and no-copper areas."""

import unittest

from pcb.harness.base.circuit import Circuit
from pcb.harness.base.geometry import Side
from pcb.harness.base.net import Net
from pcb.harness.base.pcbnew.copper_limits import (
    CopperLimits,
    check_copper_limits,
)
from pcb.harness.base.pcbnew.layout import (
    BoardLayout,
    Fiducial,
    Keepout,
    MountingHole,
)
from pcb.harness.base.pcbnew.outline import BoardOutline, Cutout
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.route import CopperLayer, Trace, Via

OUTLINE = BoardOutline(100, 80, (Cutout(Point(0, 0), 20, 10, 1.5),))


class Nets(Net):
    SIGNAL = "SIGNAL"


def board(layout: BoardLayout[Nets] | None = None) -> Circuit[Nets]:
    circuit = Circuit(Nets, outline=OUTLINE)
    circuit.layout = layout or BoardLayout(copper_layers=6, edge_clearance_mm=0.5)
    return circuit


def track(
    start: tuple[float, float],
    end: tuple[float, float],
    layer: CopperLayer = CopperLayer.TOP,
) -> Trace[Nets]:
    return Trace(Nets.SIGNAL, Point(*start), Point(*end), layer, 0.2)


class EdgeClearanceTest(unittest.TestCase):
    def test_track_half_a_millimetre_from_an_opening_is_accepted(self) -> None:
        """The opening ends at y 5, the copper edge of this track at y 5.5."""
        circuit = board()
        circuit.trace(track((-30, 5.6), (30, 5.6)))
        check_copper_limits(circuit, OUTLINE)

    def test_track_closer_to_an_opening_is_rejected(self) -> None:
        """Both ends are far away; only the middle passes too close."""
        circuit = board()
        circuit.trace(track((-30, 5.5), (30, 5.5)))
        with self.assertRaisesRegex(
            ValueError, r"SIGNAL track.*0\.400 mm.*edge or opening.*0\.500 mm"
        ):
            check_copper_limits(circuit, OUTLINE)

    def test_track_closer_to_the_outer_edge_is_rejected(self) -> None:
        circuit = board()
        circuit.trace(track((49.5, 20), (49.5, 30)))
        with self.assertRaisesRegex(ValueError, "edge or opening"):
            check_copper_limits(circuit, OUTLINE)

    def test_via_in_an_opening_is_rejected(self) -> None:
        circuit = board()
        circuit.via(Via(Nets.SIGNAL, Point(3, 0), 0.6, 0.3))
        with self.assertRaisesRegex(ValueError, "SIGNAL via.*edge or opening"):
            check_copper_limits(circuit, OUTLINE)


class ClearAreaTest(unittest.TestCase):
    antenna = Keepout("Antenna", (30, -40, 50, -20))
    inner = Keepout("Inner", (-50, -40, -30, -20), (CopperLayer.INNER_2,))
    layout: BoardLayout[Nets] = BoardLayout(
        copper_layers=6,
        keepouts=(antenna, inner),
        holes=(MountingHole("H1", Point(-30, 20), 4.2, 11),),
        fiducials=(Fiducial("FID1", Point(30, 30), Side.BOTTOM),),
    )

    def assert_rejected(self, area: str, item: Trace[Nets] | Via[Nets]) -> None:
        circuit = board(self.layout)
        if isinstance(item, Via):
            circuit.via(item)
        else:
            circuit.trace(item)
        with self.assertRaisesRegex(ValueError, f"SIGNAL.*{area}"):
            check_copper_limits(circuit, OUTLINE)

    def test_copper_in_an_antenna_area_is_rejected_on_every_layer(self) -> None:
        for layer in (CopperLayer.TOP, CopperLayer.INNER_3, CopperLayer.BOTTOM):
            with self.subTest(layer=layer):
                self.assert_rejected("Antenna", track((20, -30), (45, -30), layer))

    def test_via_in_a_keepout_is_rejected(self) -> None:
        self.assert_rejected("Antenna", Via(Nets.SIGNAL, Point(40, -30), 0.6, 0.3))

    def test_via_beside_a_keepout_counts_with_its_ring(self) -> None:
        """The area starts at x 30, the copper of this via ends at x 30.05."""
        self.assert_rejected("Antenna", Via(Nets.SIGNAL, Point(29.75, -30), 0.6, 0.3))

    def test_via_is_rejected_where_only_an_inner_layer_is_closed(self) -> None:
        """A through via leaves copper on every layer it passes."""
        self.assert_rejected("Inner", Via(Nets.SIGNAL, Point(-40, -30), 0.6, 0.3))

    def test_top_track_under_a_screw_head_is_rejected(self) -> None:
        self.assert_rejected("H1 screw head", track((-40, 25.55), (-20, 25.55)))

    def test_track_beside_a_fiducial_is_rejected_on_its_own_side(self) -> None:
        beside = ((20.0, 31.05), (40.0, 31.05))
        self.assert_rejected("FID1", track(*beside, CopperLayer.BOTTOM))
        circuit = board(self.layout)
        circuit.trace(track(*beside, CopperLayer.TOP))
        check_copper_limits(circuit, OUTLINE)

    def test_copper_outside_every_area_is_accepted(self) -> None:
        circuit = board(self.layout)
        # Under the screw head, but not on top.
        circuit.trace(track((-40, 20), (-20, 20), CopperLayer.BOTTOM))
        # Just past the screw head circle and just beside the antenna area.
        circuit.trace(track((-40, 25.65), (-20, 25.65)))
        circuit.trace(track((29.85, -39), (29.85, -21)))
        circuit.via(Via(Nets.SIGNAL, Point(29.6, -30), 0.6, 0.3))
        check_copper_limits(circuit, OUTLINE)


class LandTest(unittest.TestCase):
    """Pads arrive as polygons, because KiCad has already turned and flipped them."""

    limits = CopperLimits.of(OUTLINE, ClearAreaTest.layout)

    @staticmethod
    def land(x: float, y: float) -> tuple[Point, ...]:
        """A square land of 1 mm around a centre."""
        return tuple(
            Point(x + dx, y + dy)
            for dx, dy in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))
        )

    def test_land_must_stay_out_of_areas_that_cover_its_layer(self) -> None:
        top, bottom = (CopperLayer.TOP,), (CopperLayer.BOTTOM,)
        under_head = self.land(-30, 25.6)
        with self.assertRaisesRegex(ValueError, "U1/1.*H1 screw head"):
            self.limits.check_land("U1/1", under_head, top)
        self.limits.check_land("U1/1", under_head, bottom)
        self.limits.check_land("U1/1", self.land(-30, 26.1), top)

    def test_land_must_keep_the_edge_clearance(self) -> None:
        limits = CopperLimits(OUTLINE, 0.5, ())
        limits.check_land("J1/1", self.land(49, 0), (CopperLayer.TOP,))
        for x, y in ((49.1, 0.0), (10.9, 0.0)):
            with (
                self.subTest(x=x),
                self.assertRaisesRegex(ValueError, "J1/1.*edge or opening"),
            ):
                limits.check_land("J1/1", self.land(x, y), (CopperLayer.TOP,))
