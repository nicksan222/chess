"""Shapes know their size, and lose the same width at every edge when they are etched."""

import math
import unittest

from .shapes import Box, Shape, words

SQUARE = Shape.area([(0, 0), (4, 0), (4, 3), (0, 3)])


class ShapesTest(unittest.TestCase):
    def test_box_reaches_round_the_thickness(self) -> None:
        self.assertEqual(Shape.disc((1, 2), 0.5).box(), Box(0.75, 1.75, 1.25, 2.25))
        track = Shape.line([(0, 0), (3, 0)], 0.5)
        self.assertEqual(track.box(), Box(-0.25, -0.25, 3.25, 0.25))
        self.assertEqual(track.moved((1, 1)).box(), Box(0.75, 0.75, 4.25, 1.25))

    def test_area_counts_the_round_edges(self) -> None:
        # A bar of 3 x 0.2 mm and a whole circle of 0.2 mm at its two ends.
        track = Shape.line([(0, 0), (3, 0)], 0.2)
        self.assertAlmostEqual(track.area_mm2(), 0.6 + math.pi * 0.01)
        self.assertEqual(SQUARE.area_mm2(), 12)
        # The same area with a frame of 0.5 mm: 14 mm of sides and four rounded corners.
        rounded = Shape.area([(0, 0), (4, 0), (4, 3), (0, 3)], 0.5)
        self.assertAlmostEqual(rounded.area_mm2(), 12 + 7 + math.pi * 0.25)

    def test_box_holds_another_but_for_five_thousandths(self) -> None:
        box = Box(0, 0, 4, 3)
        self.assertTrue(box.holds(Box(-0.004, 0, 4, 3.004)))
        for outside in (
            Box(-0.006, 0, 4, 3),
            Box(0, -0.006, 4, 3),
            Box(0, 0, 4.006, 3),
            Box(0, 0, 4, 3.006),
        ):
            with self.subTest(outside):
                self.assertFalse(box.holds(outside))
        self.assertEqual(box.margin(Box(1, 0.5, 3.75, 2)), 0.25)

    def test_every_edge_moves_inwards(self) -> None:
        for name, shape, size in (
            ("disc", Shape.disc((0, 0), 0.6), (0.5, 0.5)),
            ("track", Shape.line([(0, 0), (3, 0)], 0.2), (3.1, 0.1)),
            ("rectangle", SQUARE, (3.9, 2.9)),
            ("other way round", Shape.area(SQUARE.corners[::-1]), (3.9, 2.9)),
            ("small rounding", Shape.area(SQUARE.corners, 0.02), (3.94, 2.94)),
        ):
            with self.subTest(name):
                thinned = shape.thinned(0.05)
                assert thinned is not None
                for found, wanted in zip(thinned.box().size_mm, size, strict=True):
                    self.assertAlmostEqual(found, wanted)

    def test_nothing_is_left_of_a_track_thinner_than_both_edges(self) -> None:
        self.assertIsNone(Shape.line([(0, 0), (3, 0)], 0.08).thinned(0.045))

    def test_corner_that_is_named_twice_counts_once(self) -> None:
        closed = Shape.area([(0, 0), (4, 0), (4, 0), (4, 3), (0, 3), (0, 0)])
        self.assertEqual(closed, SQUARE)

    def test_words_count_downwards_like_kicad(self) -> None:
        self.assertEqual(words((84.1, -379.3)), "(84.100, 379.300) mm")


if __name__ == "__main__":
    unittest.main()
