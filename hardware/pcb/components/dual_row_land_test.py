"""Packages with two pin rows: pin 1 upper left, counted down and back up."""

import unittest
from enum import StrEnum

from pcb.components.dual_row_land import DualRowLand
from pcb.harness import Point


class SixPins(StrEnum):
    A = "1"
    B = "2"
    C = "3"
    D = "4"
    E = "5"
    F = "6"


class ThreePins(StrEnum):
    A = "1"
    B = "2"
    C = "3"


LAND = DualRowLand(
    pad_length_mm=1.1, pad_width_mm=0.6, row_distance_mm=2.6, pin_pitch_mm=0.95
)


class DualRowLandTest(unittest.TestCase):
    def test_pins_run_down_the_left_row_and_up_the_right_one(self) -> None:
        self.assertEqual(
            {str(pad.pin): pad.center for pad in LAND.pattern(SixPins).pads},
            {
                "1": Point(-1.3, 0.95),
                "2": Point(-1.3, 0),
                "3": Point(-1.3, -0.95),
                "4": Point(1.3, -0.95),
                "5": Point(1.3, 0),
                "6": Point(1.3, 0.95),
            },
        )
        for pad in LAND.pattern(SixPins).pads:
            self.assertEqual((pad.width_mm, pad.height_mm), (1.1, 0.6))
            self.assertEqual(pad.solder_mask_margin_mm, 0.05)

    def test_a_copper_area_joins_only_the_named_pins_all_round(self) -> None:
        pattern = LAND.pattern(SixPins, whole_edge=(SixPins.B, SixPins.F))
        whole = {str(pad.pin) for pad in pattern.pads if pad.solid_zone_connection}
        self.assertEqual(whole, {"2", "6"})
        self.assertFalse(
            any(pad.solid_zone_connection for pad in LAND.pattern(SixPins).pads)
        )

    def test_courtyard_holds_the_pads_and_the_largest_body(self) -> None:
        pads_decide = LAND.courtyard((3.0, 2.0, 1.0), pins=6)
        self.assertAlmostEqual(pads_decide.width_mm, 1.1 + 2.6 + 0.5)
        self.assertAlmostEqual(pads_decide.height_mm, 2 * 0.95 + 0.6 + 0.5)
        body_decides = LAND.courtyard((4.0, 3.05, 1.0), pins=6)
        self.assertAlmostEqual(body_decides.width_mm, 4.5)
        self.assertAlmostEqual(body_decides.height_mm, 3.55)

    def test_an_odd_number_of_pins_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "even"):
            LAND.pattern(ThreePins)
