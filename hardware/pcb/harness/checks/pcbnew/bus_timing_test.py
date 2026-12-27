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

from .clock_ground_test import HEADER, Pin, Rail
from .planes_test import saved_board

SPEED_OF_LIGHT_MM_PER_NS = 299.792458


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class BusTimingTest(unittest.TestCase):
    def rise(self, *copper: Trace[Rail] | Via[Rail], pins_pf: float = 0) -> float:
        """The rise time behind 1 kΩ, so that 1 pF counts for 0.8473 ns."""
        from .bus_timing import rise_time_ns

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
        return rise_time_ns(saved_board(circuit), Rail.CLOCK, 1000, pins_pf)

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
        from .bus_timing import Dielectric, inner_track_pf_per_mm, outer_track_pf_per_mm

        for actual, permittivity in (
            (outer_track_pf_per_mm(3.081, Dielectric(1, 2.20)), 1.87),
            (inner_track_pf_per_mm(2.66, Dielectric(1.6, 2.20)), 2.20),
        ):
            expected = math.sqrt(permittivity) / (SPEED_OF_LIGHT_MM_PER_NS * 50) * 1000
            with self.subTest(permittivity=permittivity):
                self.assertAlmostEqual(actual / expected, 1, delta=0.01)

    def test_a_narrow_track_joins_the_wide_formula(self) -> None:
        """Both branches of each formula meet where one hands over to the other."""
        from .bus_timing import Dielectric, inner_track_pf_per_mm, outer_track_pf_per_mm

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

    def test_inputs_must_be_physical(self) -> None:
        import pcbnew

        from .bus_timing import Dielectric, rise_time_ns

        for pull_up, pins in ((0, 10), (1000, -1), (float("inf"), 10)):
            with (
                self.subTest(pull_up=pull_up, pins=pins),
                self.assertRaises(ValueError),
            ):
                rise_time_ns(pcbnew.BOARD(), Rail.CLOCK, pull_up, pins)
        for height, epsilon in ((0, 4.4), (0.2, 0.9)):
            with self.subTest(height=height), self.assertRaises(ValueError):
                Dielectric(height, epsilon)


if __name__ == "__main__":
    unittest.main()
