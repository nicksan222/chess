"""The flat shapes behind every clearance number."""

import unittest

from shared.dimensions.shapes import (
    Circle,
    Rect,
    gap,
    margin_inside,
    outline,
    turned,
)


class RectTest(unittest.TestCase):
    def test_a_rectangle_knows_its_size_and_centre(self) -> None:
        rect = Rect(-1.0, 3.0, 2.0, 5.0)
        self.assertEqual(rect.size_mm, (4.0, 3.0))
        self.assertEqual(rect.centre_mm, (1.0, 3.5))
        self.assertEqual(Rect.centred((1.0, 3.5), (4.0, 3.0)), rect)

    def test_growing_moves_every_edge(self) -> None:
        self.assertEqual(Rect(0, 4, 0, 2).grown(1.0), Rect(-1, 5, -1, 3))
        self.assertEqual(Rect(0, 4, 0, 2).grown(-0.5), Rect(0.5, 3.5, 0.5, 1.5))

    def test_a_rectangle_without_area_is_rejected(self) -> None:
        for edges in ((1.0, 1.0, 0.0, 2.0), (0.0, 2.0, 3.0, 1.0)):
            with self.subTest(edges=edges), self.assertRaisesRegex(ValueError, "area"):
                Rect(*edges)

    def test_a_circle_needs_a_radius(self) -> None:
        with self.assertRaisesRegex(ValueError, "radius"):
            Circle(0.0, 0.0, 0.0)

    def test_the_outline_encloses_the_shape(self) -> None:
        rect = Rect(-1.0, 3.0, 2.0, 5.0)
        self.assertEqual(outline(rect), rect)
        self.assertEqual(outline(Circle(1.0, 2.0, 3.0)), Rect(-2.0, 4.0, -1.0, 5.0))


class TurnedTest(unittest.TestCase):
    def test_quarter_turns_are_exact_and_counterclockwise(self) -> None:
        for degrees, expected in (
            (0.0, (2.0, 1.0)),
            (90.0, (-1.0, 2.0)),
            (180.0, (-2.0, -1.0)),
            (270.0, (1.0, -2.0)),
            (-90.0, (1.0, -2.0)),
        ):
            with self.subTest(degrees=degrees):
                self.assertEqual(turned((2.0, 1.0), degrees), expected)

    def test_other_angles_are_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "quarter turn"):
            turned((1.0, 0.0), 45.0)


class GapTest(unittest.TestCase):
    def test_rectangles_beside_each_other_and_corner_to_corner(self) -> None:
        unit = Rect(0, 1, 0, 1)
        self.assertAlmostEqual(gap(unit, Rect(3, 4, 0, 1)), 2.0)
        self.assertAlmostEqual(gap(unit, Rect(4, 5, 5, 6)), 5.0)
        self.assertAlmostEqual(gap(unit, Rect(1.3, 2, 1.4, 2)), 0.5)

    def test_overlapping_shapes_have_a_negative_gap(self) -> None:
        unit = Rect(0, 1, 0, 1)
        self.assertAlmostEqual(gap(unit, Rect(0.7, 2, 0, 1)), -0.3)
        self.assertLess(gap(Circle(0.5, 0.5, 0.1), unit), 0.0)
        self.assertAlmostEqual(gap(Circle(0, 0, 1), Circle(1.5, 0, 1)), -0.5)

    def test_a_circle_uses_the_nearest_point_of_a_rectangle(self) -> None:
        rect = Rect(0, 2, 0, 2)
        self.assertAlmostEqual(gap(Circle(5, 1, 1), rect), 2.0)
        self.assertAlmostEqual(gap(rect, Circle(5, 6, 1)), 4.0)

    def test_circles_use_their_centres(self) -> None:
        self.assertAlmostEqual(gap(Circle(0, 0, 1), Circle(3, 4, 1)), 3.0)


class MarginInsideTest(unittest.TestCase):
    def test_the_smallest_margin_counts(self) -> None:
        outer = Rect(0, 10, 0, 10)
        self.assertAlmostEqual(margin_inside(Rect(1, 5, 2, 9), outer), 1.0)
        self.assertAlmostEqual(margin_inside(Circle(5, 7, 2), outer), 1.0)

    def test_a_shape_that_sticks_out_has_a_negative_margin(self) -> None:
        self.assertAlmostEqual(margin_inside(Circle(1, 5, 2), Rect(0, 10, 0, 10)), -1.0)


if __name__ == "__main__":
    unittest.main()
