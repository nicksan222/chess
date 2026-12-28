"""Read ways of known length back from a small board, and refuse nets without one."""

import importlib.util
import unittest
from itertools import pairwise
from typing import TYPE_CHECKING

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    CopperLayer,
    Endpoint,
    Placement,
    Point,
    Trace,
    Via,
)
from pcb.harness.base.pcbnew.layout import BoardLayout, Plane

from .clock_ground_test import HEADER, Pin, Rail
from .planes_test import saved_board

if TYPE_CHECKING:
    from .net_routes import NetRoute

PLACES = {"J1": Placement(-20, 0), "J2": Placement(20, 0), "J3": Placement(0, 15)}
FIRST, SECOND, THIRD = (Endpoint(reference, Pin.CLOCK) for reference in PLACES)


def track(
    *corners: tuple[float, float],
    layer: CopperLayer = CopperLayer.TOP,
    width_mm: float = 0.2,
) -> tuple[Trace[Rail], ...]:
    return tuple(
        Trace(Rail.CLOCK, Point(*start), Point(*end), layer, width_mm)
        for start, end in pairwise(corners)
    )


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class NetRoutesTest(unittest.TestCase):
    def route(
        self, *copper: Trace[Rail] | Via[Rail], planes: tuple[Plane[Rail], ...] = ()
    ) -> "NetRoute":
        """Three headers whose clock pins ``copper`` joins."""
        from .net_routes import net_routes

        circuit = Circuit(Rail, outline=BoardOutline(60, 50))
        circuit.layout = BoardLayout(copper_layers=4, planes=planes)
        for reference, placement in PLACES.items():
            circuit.place(
                BoardComponent,
                reference=reference,
                definition=HEADER,
                placement=placement,
                purpose="end of the clock",
                pins=dict(zip(Pin, Rail, strict=True)),
            )
        for item in copper:
            if isinstance(item, Via):
                circuit.via(item)
            else:
                circuit.trace(item)
        return net_routes(saved_board(circuit), [Rail.CLOCK])[Rail.CLOCK.label]

    def test_a_way_follows_every_corner_width_and_layer(self) -> None:
        """24 mm on top, then 16 mm below; the branch leaves the middle of a track."""
        route = self.route(
            *track((-20, 0), (4, 0)),
            Via(Rail.CLOCK, Point(4, 0), 0.6, 0.3),
            *track((4, 0), (20, 0), layer=CopperLayer.BOTTOM, width_mm=0.31),
            *track((0, 0), (0, 15)),
        )
        self.assertAlmostEqual(route.length_mm(FIRST, SECOND), 40)
        self.assertAlmostEqual(route.length_mm(SECOND, THIRD), 35)
        widths = [round(part.width_mm, 2) for part in route.way(FIRST, SECOND)]
        self.assertEqual(widths, [0.2, 0.2, 0.31])
        self.assertEqual(len(route.vias), 1)

    def test_a_track_that_ends_at_the_rim_of_a_pad_reaches_it(self) -> None:
        """The land is 1.4 mm wide, so a track may end 0.6 mm from its centre."""
        route = self.route(
            *track((-20, 0), (19.4, 0)), *track((-20, 0), (-20, 15), (0, 15))
        )
        self.assertAlmostEqual(route.length_mm(FIRST, SECOND), 39.4)

    def test_a_net_without_a_single_way_is_refused(self) -> None:
        line = track((-20, 0), (20, 0))
        branch = track((0, 0), (0, 15))
        for copper, message in (
            (line, "CLOCK is not in one piece"),
            ((*line, *track((0, 0.5), (0, 15))), "CLOCK is not in one piece"),
            ((*line, *branch, *track((0, 15), (20, 0))), "CLOCK form a loop"),
        ):
            with (
                self.subTest(message=message, tracks=len(copper)),
                self.assertRaisesRegex(ValueError, message),
            ):
                self.route(*copper)

    def test_a_net_with_a_plane_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "CLOCK.* have planes"):
            self.route(planes=(Plane(Rail.CLOCK, CopperLayer.INNER_1),))


if __name__ == "__main__":
    unittest.main()
