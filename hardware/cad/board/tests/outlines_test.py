"""The flat outlines that printed cutters and drawn parts are made from."""

import unittest
from math import atan2, degrees, dist, hypot, sqrt

from cad.components.outlines import circle, hexagon, rounded_rectangle, slot
from shared.dimensions import Rect


class CircleAndHexagonTest(unittest.TestCase):
    def test_a_circle_has_no_doubled_point_and_its_diameter(self) -> None:
        outline = circle((3.0, 4.0), 5.0)
        self.assertEqual(len({(round(x, 6), round(y, 6)) for x, y in outline}), 72)
        for point in outline:
            self.assertAlmostEqual(dist(point, (3.0, 4.0)), 2.5)

    def test_a_hexagon_is_measured_across_its_flats(self) -> None:
        outline = hexagon((1.0, 2.0), 5.0)
        ys = [y for _, y in outline]
        self.assertAlmostEqual(max(ys) - min(ys), 5.0)
        self.assertAlmostEqual(max(x for x, _ in outline), 1.0 + 5.0 / sqrt(3.0))


class RoundedRectangleTest(unittest.TestCase):
    RECT = Rect(-10.0, 30.0, 5.0, 25.0)

    def test_it_reaches_every_edge_of_its_rectangle(self) -> None:
        outline = rounded_rectangle(self.RECT, 4.0)
        xs, ys = [x for x, _ in outline], [y for _, y in outline]
        self.assertAlmostEqual(min(xs), self.RECT.x0)
        self.assertAlmostEqual(max(xs), self.RECT.x1)
        self.assertAlmostEqual(min(ys), self.RECT.y0)
        self.assertAlmostEqual(max(ys), self.RECT.y1)

    def test_every_corner_is_an_arc_of_the_radius(self) -> None:
        for x, y in rounded_rectangle(self.RECT, 4.0):
            nearest = (min(max(x, -6.0), 26.0), min(max(y, 9.0), 21.0))
            self.assertAlmostEqual(dist((x, y), nearest), 4.0)

    def test_a_radius_wider_than_half_the_rectangle_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "does not fit"):
            rounded_rectangle(self.RECT, 10.1)


class SlotTest(unittest.TestCase):
    def test_it_has_its_length_along_the_direction_and_its_width_across(self) -> None:
        outline = slot((10.0, -20.0), (3.4, 5.0), (3.0, 4.0))
        along = [(x - 10.0) * 0.6 + (y + 20.0) * 0.8 for x, y in outline]
        across = [(x - 10.0) * -0.8 + (y + 20.0) * 0.6 for x, y in outline]
        self.assertAlmostEqual(max(along), 2.5)
        self.assertAlmostEqual(min(along), -2.5)
        self.assertAlmostEqual(max(across), 1.7)
        self.assertAlmostEqual(min(across), -1.7)

    def test_its_ends_are_half_circles(self) -> None:
        for x, y in slot((0.0, 0.0), (3.4, 5.0), (0.0, 1.0)):
            self.assertAlmostEqual(hypot(x, abs(y) - 0.8), 1.7)

    def test_a_slot_shorter_than_wide_or_without_direction_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "longer than wide"):
            slot((0.0, 0.0), (5.0, 3.4), (1.0, 0.0))
        with self.assertRaisesRegex(ValueError, "direction"):
            slot((0.0, 0.0), (3.4, 5.0), (0.0, 0.0))

    def test_outlines_run_counterclockwise(self) -> None:
        """A prism takes its outside from the direction of its outline."""
        outline = slot((0.0, 0.0), (3.4, 5.0), (1.0, 0.0))
        turns = [
            degrees(atan2(ax * by - ay * bx, ax * bx + ay * by))
            for (ax, ay), (bx, by) in zip(
                outline, (*outline[1:], outline[0]), strict=True
            )
        ]
        self.assertAlmostEqual(sum(turns), 360.0)


if __name__ == "__main__":
    unittest.main()
