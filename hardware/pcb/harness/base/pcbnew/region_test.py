"""Check the one distance rule behind openings, no-copper areas and screw heads."""

import math
import unittest

from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.region import Region, enclosed_area


class RegionTest(unittest.TestCase):
    def test_distance_is_measured_to_the_rounded_edge(self) -> None:
        """The corner arc gives way: a square corner would sit closer to the point."""
        region = Region(Point(10, 20), 8, 4, 1)
        self.assertAlmostEqual(region.distance(Point(16, 20)), 2)
        self.assertAlmostEqual(region.distance(Point(10, 23)), 1)
        # The corner arc is centred 1 mm inside both sides, at (13, 21).
        self.assertAlmostEqual(region.distance(Point(16, 25)), 4)
        self.assertAlmostEqual(region.distance(Point(14, 22)), math.sqrt(2) - 1)

    def test_distance_is_negative_inside(self) -> None:
        region = Region(Point(0, 0), 8, 4, 1)
        self.assertAlmostEqual(region.distance(Point(0, 0)), -2)
        self.assertAlmostEqual(region.distance(Point(3.5, 0)), -0.5)

    def test_circle_is_round_in_every_direction(self) -> None:
        circle = Region.circle(Point(1, 1), 11)
        for degrees in range(0, 360, 15):
            angle = math.radians(degrees)
            point = Point(1 + 7 * math.cos(angle), 1 + 7 * math.sin(angle))
            self.assertAlmostEqual(circle.distance(point), 1.5)

    def test_segment_distance_finds_the_closest_approach(self) -> None:
        """Both ends can be far away while the middle passes close by."""
        region = Region(Point(0, 0), 4, 4, 1)
        passing = region.segment_distance(Point(-50, 3), Point(50, 3))
        self.assertAlmostEqual(passing, 1, places=5)
        # A diagonal past the corner arc, which is centred on (1, 1).
        diagonal = region.segment_distance(Point(4, 0), Point(0, 4))
        self.assertAlmostEqual(diagonal, math.sqrt(2) - 1, places=5)

    def test_segment_crossing_the_region_has_a_negative_distance(self) -> None:
        square = Region(Point(0, 0), 4, 4, 0)
        self.assertLess(square.segment_distance(Point(-9, 0), Point(9, 0)), 0)
        # Cutting one corner leaves both ends and the centre line outside.
        self.assertLess(square.segment_distance(Point(1, 2.5), Point(2.5, 1)), 0)

    def test_overlap_sees_crossing_contained_and_surrounding_shapes(self) -> None:
        region = Region(Point(0, 0), 4, 4, 1)

        def box(x: float, y: float, half: float) -> tuple[Point, ...]:
            return (
                Point(x - half, y - half),
                Point(x + half, y - half),
                Point(x + half, y + half),
                Point(x - half, y + half),
            )

        for x, y in ((2, 0), (-2, 0), (0, 2), (0, -2)):
            self.assertTrue(region.overlaps(box(x, y, 1)), (x, y))
        self.assertTrue(region.overlaps(box(0, 0, 0.5)))
        self.assertTrue(region.overlaps(box(0, 0, 9)))
        self.assertFalse(region.overlaps(box(3, 0, 1)))
        self.assertFalse(region.overlaps(box(9, 9, 1)))

    def test_overlap_respects_the_rounded_corner(self) -> None:
        """A small square fits in the space the corner arc leaves free."""
        region = Region(Point(0, 0), 4, 4, 2)
        corner = (Point(1.5, 1.5), Point(2, 1.5), Point(2, 2), Point(1.5, 2))
        self.assertFalse(region.overlaps(corner))

    def test_polygon_contains_the_region_and_little_more(self) -> None:
        circle = Region.circle(Point(3, -4), 11)
        polygon = circle.polygon()
        edges = zip(polygon, (*polygon[1:], polygon[0]), strict=True)
        for start, end in edges:
            self.assertAlmostEqual(circle.segment_distance(start, end), 0, places=5)
            self.assertLess(circle.distance(start), 0.002)
        self.assertEqual(len(Region(Point(0, 0), 4, 2, 0).polygon()), 4)

    def test_enclosed_area_does_not_depend_on_direction(self) -> None:
        triangle = (Point(1, 1), Point(5, 1), Point(1, 4))
        self.assertAlmostEqual(enclosed_area(triangle), 6)
        self.assertAlmostEqual(enclosed_area(triangle[::-1]), 6)

    def test_impossible_shapes_are_rejected(self) -> None:
        for width, height, radius in (
            (0, 4, 0),
            (4, -1, 0),
            (4, math.nan, 0),
            (4, 4, -0.1),
            (4, 4, 2.1),
            (4, 4, math.inf),
        ):
            with (
                self.subTest(width=width, height=height, radius=radius),
                self.assertRaisesRegex(ValueError, "region"),
            ):
                Region(Point(0, 0), width, height, radius)
