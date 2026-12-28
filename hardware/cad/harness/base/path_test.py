"""A part is looked at everywhere on its way, but not on its seat."""

import unittest
from itertools import pairwise
from math import dist

from .path import SEAT, SHORT_OF_SEAT_MM, stops


class StopsTest(unittest.TestCase):
    def test_a_way_is_walked_in_small_steps_to_just_before_the_seat(self) -> None:
        places = stops(((0.0, 0.0, 10.0),), step_mm=0.5)
        self.assertEqual(places[0], (0.0, 0.0, 10.0))
        self.assertAlmostEqual(dist(places[-1], SEAT), SHORT_OF_SEAT_MM)
        self.assertTrue(all(dist(a, b) <= 0.5 + 1e-9 for a, b in pairwise(places)))
        self.assertEqual(len(places), 21)

    def test_a_way_round_a_corner_passes_the_corner(self) -> None:
        corner = (12.0, 0.0, 0.0)
        places = stops(((12.0, 0.0, -20.0), corner), step_mm=2.0)
        self.assertIn(corner, places)
        before, after = places[: places.index(corner)], places[places.index(corner) :]
        self.assertTrue(all(x == 12.0 and z < 0.0 for x, _, z in before))
        self.assertTrue(all(z == 0.0 for _, _, z in after))

    def test_a_way_without_a_start_is_refused(self) -> None:
        for way in ((), (SEAT,), ((0.0, 0.0, 5.0), SEAT)):
            with self.subTest(way=way), self.assertRaisesRegex(ValueError, "seat"):
                stops(way)


if __name__ == "__main__":
    unittest.main()
