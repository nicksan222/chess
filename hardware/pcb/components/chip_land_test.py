"""The shape of every two-terminal chip: two pads along X and room around them."""

import unittest
from enum import StrEnum

from pcb.components.chip_land import ChipLand


class Pin(StrEnum):
    LEFT = "1"
    RIGHT = "2"


LAND = ChipLand(pad_length_mm=0.6, pad_width_mm=0.9, gap_mm=1.0)


class ChipLandTest(unittest.TestCase):
    def test_pads_stand_a_gap_apart_with_pin_one_on_the_left(self) -> None:
        left, right = LAND.pattern(Pin.LEFT, Pin.RIGHT).pads
        self.assertEqual((left.pin, right.pin), (Pin.LEFT, Pin.RIGHT))
        self.assertAlmostEqual(left.center.x_mm + left.width_mm / 2, -0.5)
        self.assertAlmostEqual(right.center.x_mm - right.width_mm / 2, 0.5)
        for pad in (left, right):
            self.assertEqual((pad.width_mm, pad.height_mm), (0.6, 0.9))
            self.assertEqual(pad.center.y_mm, 0)
            self.assertEqual(pad.solder_mask_margin_mm, 0.05)

    def test_courtyard_leaves_a_quarter_millimetre_around_pads_and_part(self) -> None:
        for envelope_mm, expected in (
            ((1.6, 0.8, 0.5), (2.7, 1.4)),  # The pads reach further both ways.
            ((3.0, 1.1, 0.5), (3.5, 1.6)),  # The part does.
        ):
            with self.subTest(envelope=envelope_mm):
                courtyard = LAND.courtyard(envelope_mm)
                self.assertAlmostEqual(courtyard.width_mm, expected[0])
                self.assertAlmostEqual(courtyard.height_mm, expected[1])

    def test_a_land_without_copper_or_gap_is_rejected(self) -> None:
        for sizes in ((0, 1, 1), (1, 0, 1), (1, 1, 0), (float("nan"), 1, 1)):
            with (
                self.subTest(sizes=sizes),
                self.assertRaisesRegex(ValueError, "positive"),
            ):
                ChipLand(*sizes)
