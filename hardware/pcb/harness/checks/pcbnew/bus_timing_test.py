"""Compare the capacitance formulas with textbook lines, then measure a board."""

import importlib.util
import math
import unittest

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    CopperLayer,
    Placement,
    Point,
    Trace,
    Via,
)
from pcb.harness.base.pcbnew.layout import BoardLayout
from pcb.harness.base.pcbnew.stackup import Dielectric

from .clock_ground_test import HEADER, Pin, Rail
from .planes_test import saved_board

SPEED_OF_LIGHT_MM_PER_NS = 299.792458
# One sheet of 7628 prepreg, as below many outer tracks.
PREPREG = Dielectric(0.2104, 4.4)


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class BusTimingTest(unittest.TestCase):
    def rise(
        self,
        *copper: Trace[Rail] | Via[Rail],
        pins_pf: float = 0,
        plugged_pf: float = 0,
    ) -> float:
        """The rise time behind 1 kΩ, so that 1 pF counts for 0.8473 ns."""
        from .bus_timing import BusLoad, rise_time_ns

        circuit = Circuit(Rail, outline=BoardOutline(140, 30))
        circuit.layout = BoardLayout(copper_layers=4)
        for reference, x in (("J1", -50), ("J2", 50)):
            circuit.place(
                BoardComponent,
                reference=reference,
                definition=HEADER,
                placement=Placement(x, 0),
                purpose="bus end",
                pins=dict(zip(Pin, Rail, strict=True)),
            )
        for item in copper:
            if isinstance(item, Via):
                circuit.via(item)
            else:
                circuit.trace(item)
        return rise_time_ns(
            saved_board(circuit),
            Rail.CLOCK,
            1000,
            BusLoad(pins_pf, plugged_pf),
            PREPREG,
        )

    @staticmethod
    def track(
        start: float, end: float, layer: CopperLayer = CopperLayer.TOP
    ) -> Trace[Rail]:
        return Trace(Rail.CLOCK, Point(start, 0), Point(end, 0), layer, 0.31)

    def test_textbook_lines_of_50_ohm(self) -> None:
        """Pozar, Microwave Engineering, third edition, examples 3.7 (outer) and 3.5 (inner).

        A line of impedance Z has sqrt(effective permittivity) / (c Z) of
        capacitance per length.
        """
        from .bus_timing import inner_track_pf_per_mm, outer_track_pf_per_mm

        for actual, permittivity in (
            (outer_track_pf_per_mm(3.081, Dielectric(1, 2.20)), 1.87),
            (inner_track_pf_per_mm(2.66, Dielectric(1.6, 2.20)), 2.20),
        ):
            expected = math.sqrt(permittivity) / (SPEED_OF_LIGHT_MM_PER_NS * 50) * 1000
            with self.subTest(permittivity=permittivity):
                self.assertAlmostEqual(actual / expected, 1, delta=0.01)

    def test_a_track_between_planes_agrees_with_the_exact_solution(self) -> None:
        """Cohn: C / permittivity = 4 K(k) / K(k'), where k = tanh(pi w / 2 b).

        1 / K is the arithmetic-geometric mean of 1 and the other modulus, times 2 / pi.
        """
        from .bus_timing import inner_track_pf_per_mm

        def mean(first: float, second: float) -> float:
            while first - second > 1e-12:
                first, second = (first + second) / 2, math.sqrt(first * second)
            return first

        for ratio in (0.05, 0.1, 0.2, 0.35, 1, 2):
            angle = math.pi * ratio / 2
            squares = 4 * mean(1, math.tanh(angle)) / mean(1, 1 / math.cosh(angle))
            actual = inner_track_pf_per_mm(ratio, Dielectric(0.5, 1))
            with self.subTest(ratio=ratio):
                self.assertAlmostEqual(actual / (8.854e-3 * squares), 1, delta=0.015)

    def test_a_narrow_track_joins_the_wide_formula(self) -> None:
        """Both branches of each formula meet where one hands over to the other."""
        from .bus_timing import inner_track_pf_per_mm, outer_track_pf_per_mm

        for density, width in (
            (outer_track_pf_per_mm, 1.0),
            (inner_track_pf_per_mm, 0.7),
        ):
            below, above = (
                density(width + step, Dielectric(1, 4.4)) for step in (-1e-6, 1e-6)
            )
            with self.subTest(width=width):
                self.assertAlmostEqual(below / above, 1, delta=0.01)

    def test_length_vias_and_pins_add_up(self) -> None:
        """0.31 mm over 0.2104 mm of FR-4 has 0.1034 pF/mm outside, 0.1835 inside."""
        for copper, pins_pf, expected_pf in (
            ((self.track(-50, 50),), 0, 10.34),
            ((self.track(-50, 50),), 10, 30.34),
            ((self.track(-50, 50, CopperLayer.INNER_1),), 0, 18.35),
            (
                (
                    self.track(-50, 0),
                    Via(Rail.CLOCK, Point(0, 0), 0.6, 0.3),
                    self.track(0, 50, CopperLayer.BOTTOM),
                ),
                0,
                10.84,
            ),
        ):
            with self.subTest(expected_pf=expected_pf):
                self.assertAlmostEqual(
                    self.rise(*copper, pins_pf=pins_pf),
                    0.8473 * expected_pf,
                    delta=0.02,
                )

    def test_a_longer_bus_rises_later(self) -> None:
        detour = (self.track(-50, 50), self.track(50, 65))
        self.assertGreater(self.rise(*detour), self.rise(self.track(-50, 50)) * 1.14)

    def test_an_unrouted_bus_has_no_rise_time(self) -> None:
        with self.assertRaisesRegex(ValueError, "CLOCK has no routed track"):
            self.rise()

    def test_what_is_plugged_into_the_board_counts_once(self) -> None:
        track = self.track(-50, 50)
        bare, plugged = self.rise(track), self.rise(track, plugged_pf=100)
        self.assertAlmostEqual(plugged - bare, 84.73, places=2)

    def test_inputs_must_be_physical(self) -> None:
        import pcbnew

        from .bus_timing import BusLoad, rise_time_ns

        # An empty board has no tracks, which is an error of its own.
        for pull_up in (0, -1, float("inf")):
            with (
                self.subTest(pull_up=pull_up),
                self.assertRaisesRegex(ValueError, "needs a pull-up"),
            ):
                rise_time_ns(pcbnew.BOARD(), Rail.CLOCK, pull_up, BusLoad(10), PREPREG)
        for load in ((-1,), (10, -1), (float("inf"),)):
            with (
                self.subTest(load=load),
                self.assertRaisesRegex(ValueError, "the load of a bus"),
            ):
                BusLoad(*load)
        for height, epsilon in ((0, 4.4), (0.2, 0.9)):
            with self.subTest(height=height), self.assertRaises(ValueError):
                Dielectric(height, epsilon)


if __name__ == "__main__":
    unittest.main()
