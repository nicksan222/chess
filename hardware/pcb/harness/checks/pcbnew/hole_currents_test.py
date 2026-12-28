"""Holes that share a current known on paper must come out with their part of it."""

import importlib.util
import unittest
from collections.abc import Mapping
from typing import TYPE_CHECKING

from pcb.harness import CopperLayer, Endpoint, Placement, Point, Side, Via

from . import ampacity_test
from .ampacity_test import LOAD, SOURCE, STACK, Rail, strip

if TYPE_CHECKING:
    from .hole_currents import HoleCurrent


def via(x_mm: float, y_mm: float, drill_mm: float = 0.3) -> Via[Rail]:
    return Via(Rail.SUPPLY, Point(x_mm, y_mm), drill_mm + 0.3, drill_mm)


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class HoleCurrentsTest(unittest.TestCase):
    def holes(
        self, *vias: Via[Rail], amps: Mapping[Endpoint, float] | None = None
    ) -> "tuple[HoleCurrent, ...]":
        """Two amperes from a pad on top into one below, over strips 4 mm wide."""
        from .hole_currents import hole_currents

        pads = ampacity_test.RailDropTest.ends(
            Placement(-20, 0), Placement(20, 0, side=Side.BOTTOM)
        )
        board = ampacity_test.RailDropTest.board(
            pads,
            strip((-20, 0), (10, 0), 4),
            strip((-10, 0), (20, 0), 4, CopperLayer.BOTTOM),
            *vias,
        )
        return hole_currents(
            board, Rail.SUPPLY, amps or {SOURCE: 2.0, LOAD: -2.0}, STACK, 0.25
        )

    def test_a_single_via_carries_everything(self) -> None:
        """By hand: a wall of 0.0159 mm2 is 24.7 square mils, which 1 A warms by 24 K."""
        (hole,) = self.holes(via(0, 0))
        self.assertAlmostEqual(hole.amps, 2.0, places=4)
        self.assertEqual((hole.place, hole.drill_mm), ("(0.00, 0.00)", 0.3))
        (half,) = self.holes(via(0, 0), amps={SOURCE: 1.0, LOAD: -1.0})
        self.assertAlmostEqual(half.rise_kelvin, 24.3, delta=0.1)

    def test_vias_side_by_side_share_the_current(self) -> None:
        first, second = self.holes(via(0, 1), via(0, -1))
        self.assertAlmostEqual(first.amps, 1.0, delta=0.01)
        self.assertAlmostEqual(second.amps, 1.0, delta=0.01)

    def test_three_vias_in_a_row_divide_it_like_resistors(self) -> None:
        """The outer ones carry 2 (R + r) / (2 R + 3 r) of it each, by Kirchhoff's laws.

        R is 9 mm of strip, 4 mm wide and 0.035 mm thick, and r a wall of 0.0159 mm2, 1.6 mm
        long. Both are given in units of the resistivity.
        """
        strip_ohms, wall_ohms = 9 / 4 / 0.035, 1.6 / 0.0159
        outer = 2 * (strip_ohms + wall_ohms) / (2 * strip_ohms + 3 * wall_ohms)
        amps = {
            hole.place: hole.amps
            for hole in self.holes(*(via(x, 0) for x in (-9, 0, 9)))
        }
        self.assertAlmostEqual(amps["(-9.00, 0.00)"], outer, delta=0.02)
        self.assertAlmostEqual(amps["(9.00, 0.00)"], outer, delta=0.02)
        self.assertAlmostEqual(amps["(0.00, 0.00)"], 2 - 2 * outer, delta=0.02)

    def test_currents_that_cannot_flow_are_refused(self) -> None:
        for amps, message in (
            ({SOURCE: 1.0, LOAD: -0.9}, "not all current"),
            ({SOURCE: 1.0, Endpoint("J9", "1"): -1.0}, "J9/1 has no pad"),
        ):
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                self.holes(via(0, 0), amps=amps)


if __name__ == "__main__":
    unittest.main()
