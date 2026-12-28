"""Neighbours are found by layer, net, direction and distance."""

import importlib.util
import unittest
from typing import TYPE_CHECKING

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    CopperLayer,
    Placement,
    Point,
    Trace,
)
from pcb.harness.base.pcbnew.layout import BoardLayout

from .clock_ground_test import HEADER, Pin, Rail
from .planes_test import saved_board

if TYPE_CHECKING:
    from .parallel_tracks import Stretch


def track(
    net: Rail,
    start: tuple[float, float],
    end: tuple[float, float],
    layer: CopperLayer = CopperLayer.TOP,
    width_mm: float = 0.2,
) -> Trace[Rail]:
    return Trace(net, Point(*start), Point(*end), layer, width_mm)


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class ParallelTracksTest(unittest.TestCase):
    def stretches(
        self, *others: Trace[Rail]
    ) -> dict[tuple[str, str], tuple["Stretch", ...]]:
        """What lies beside a clock track of 30 mm on the top layer."""
        from .parallel_tracks import parallel_tracks

        circuit = Circuit(Rail, outline=BoardOutline(80, 50))
        circuit.layout = BoardLayout(copper_layers=4)
        circuit.place(
            BoardComponent,
            reference="J1",
            definition=HEADER,
            placement=Placement(0, -15),
            purpose="gives every net a pin",
            pins=dict(zip(Pin, Rail, strict=True)),
        )
        for trace in (track(Rail.CLOCK, (-10, 0), (20, 0)), *others):
            circuit.trace(trace)
        nets = (Rail.CLOCK, Rail.GROUND)
        return parallel_tracks(saved_board(circuit), nets, reach_mm=2.0)

    def test_neighbours_are_found_from_both_sides(self) -> None:
        """They share 25 mm. The second one runs the other way and is wider."""
        found = self.stretches(
            track(Rail.GROUND, (30, 0.65), (-5, 0.65), width_mm=0.31)
        )
        self.assertEqual(set(found), {("CLOCK", "GND"), ("GND", "CLOCK")})
        (seen,) = found["CLOCK", "GND"]
        self.assertAlmostEqual(seen.length_mm, 25)
        self.assertAlmostEqual(seen.centres_mm, 0.65)
        self.assertEqual(seen.widths_mm, (0.2, 0.31))
        (back,) = found["GND", "CLOCK"]
        self.assertAlmostEqual(back.length_mm, 25)
        self.assertEqual(back.widths_mm, (0.31, 0.2))

    def test_other_tracks_are_no_neighbours(self) -> None:
        beside = (-10, 0.6), (20, 0.6)
        for name, other in {
            "the other face": track(Rail.GROUND, *beside, layer=CopperLayer.BOTTOM),
            "the same net": track(Rail.CLOCK, *beside),
            "a net that nobody asked for": track(Rail.SUPPLY, *beside),
            "too far away": track(Rail.GROUND, (-10, 2.1), (20, 2.1)),
            "at an angle": track(Rail.GROUND, (-10, 0.5), (20, 2.0)),
            "one after the other": track(Rail.GROUND, (20.3, 0.6), (30, 0.6)),
        }.items():
            with self.subTest(name):
                self.assertEqual(self.stretches(other), {})


if __name__ == "__main__":
    unittest.main()
