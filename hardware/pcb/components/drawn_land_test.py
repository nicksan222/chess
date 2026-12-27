"""The comparison with a maker's land table must find each size that is off."""

import unittest
from dataclasses import replace

from pcb.components.drawn_land import DrawnLand
from pcb.components.native_part import NativePad
from pcb.harness import PadShape

DRAWN = DrawnLand(
    gap=(0.9, 1.1), pad_length=(0.6, 0.6), pad_width=(0.8, 1.0), overall=(2.2, 2.3)
)
LEFT = NativePad(-0.8, 0, 0.6, 0.9, PadShape.RECTANGLE, "A")
RIGHT = replace(LEFT, x_mm=0.8, net="B")


class DrawnLandTest(unittest.TestCase):
    def test_a_land_within_the_table_has_no_misfit(self) -> None:
        self.assertEqual(DRAWN.misfits({"1": LEFT, "2": RIGHT}), [])

    def test_every_size_outside_its_range_is_named(self) -> None:
        for left, expected in (
            (replace(LEFT, height_mm=1.1), ["pad width 1.1", "pads differ"]),
            (replace(LEFT, width_mm=0.7), ["pad length 0.7", "pads differ"]),
            (replace(LEFT, x_mm=-0.7), ["overall 2.1", "off centre"]),
            (replace(LEFT, x_mm=-1.0), ["gap 1.2", "overall 2.4", "off centre"]),
            (replace(LEFT, y_mm=0.1), ["off centre"]),
            (replace(LEFT, shape=PadShape.OVAL), ["pads differ"]),
        ):
            with self.subTest(expected=expected):
                self.assertEqual(DRAWN.misfits({"1": left, "2": RIGHT}), expected)

    def test_pin_one_on_the_right_is_a_misfit(self) -> None:
        self.assertEqual(
            DRAWN.misfits({"1": RIGHT, "2": LEFT}),
            ["gap -2.2", "overall -1.0", "pin 1 on the right"],
        )

    def test_another_pad_is_a_misfit(self) -> None:
        self.assertEqual(
            DRAWN.misfits({"1": LEFT, "2": RIGHT, "3": RIGHT}), ["pads 1, 2, 3"]
        )
