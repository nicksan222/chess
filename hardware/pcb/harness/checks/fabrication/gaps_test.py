"""Gaps between shapes agree with sums on paper, and no pair within reach is lost."""

import unittest
from itertools import combinations
from random import Random

from .gaps import gaps_among, gaps_between, is_below
from .shapes import Shape

PAD = Shape.area([(0, 0), (2, 0), (2, 1), (0, 1)])
# A square of 6 mm with a square hole of 2 mm, which one cut joins to the outside.
PLANE = Shape.area(
    [
        *((0, 0), (6, 0), (6, 3), (4, 3), (4, 2), (2, 2)),
        *((2, 4), (4, 4), (4, 3), (6, 3), (6, 6), (0, 6)),
    ]
)


def gap(one: Shape, other: Shape, reach_mm: float = 10) -> float | None:
    """The gap as both functions and both orders find it."""
    found = {
        gaps_between([one], [other], reach_mm).get((0, 0)),
        gaps_between([other], [one], reach_mm).get((0, 0)),
        gaps_among([one, other], reach_mm).get((0, 1)),
    }
    if len(found) != 1:
        raise AssertionError(f"different gaps for the same two shapes: {found}")
    return found.pop()


class GapsTest(unittest.TestCase):
    def test_gap_is_the_shortest_way_between_the_edges(self) -> None:
        track = Shape.line([(0, 0), (3, 0)], 0.5)
        for name, one, other, expected in (
            ("two discs", Shape.disc((0, 0), 1), Shape.disc((3, 4), 2), 3.5),
            ("disc beside a track", track, Shape.disc((1, 2), 1), 1.25),
            ("disc after a track", track, Shape.disc((6, 4), 1), 4.25),
            ("two tracks", track, Shape.line([(0, 1), (3, 1)], 0.5), 0.5),
            ("pad and disc at its corner", PAD, Shape.disc((5, 5), 2), 4),
            ("two pads", PAD, PAD.moved((3, 0)), 1),
        ):
            with self.subTest(name):
                self.assertEqual(gap(one, other), expected)

    def test_shapes_that_meet_have_no_gap(self) -> None:
        for name, one, other in (
            ("end on an edge", PAD, Shape(((2, 0.5),))),
            (
                "tracks that cross",
                Shape.line([(0, 0), (2, 2)], 0),
                Shape.line([(0, 2), (2, 0)], 0),
            ),
            ("place inside a pad", PAD, Shape(((1, 0.5),))),
            ("pad inside a pad", PAD, Shape.area([(0.5, 0.4), (1, 0.4), (1, 0.6)])),
        ):
            with self.subTest(name):
                self.assertEqual(gap(one, other), 0)

    def test_hole_in_a_plane_is_no_copper(self) -> None:
        for name, place, expected in (
            ("in the copper", (1, 1), 0),
            ("in the copper beyond the cut", (5, 5), 0),
            ("in the hole", (3, 3.5), 0.5),
            ("on the height of the cut", (3, 3), 1),
            ("outside", (-1, 3), 1),
        ):
            with self.subTest(name):
                self.assertEqual(gap(PLANE, Shape((place,))), expected)

    def test_only_shapes_within_reach_are_found(self) -> None:
        self.assertEqual(gap(PAD, PAD.moved((3, 0)), 1), 1)
        self.assertIsNone(gap(PAD, PAD.moved((3, 0)), 0.99))
        self.assertEqual(gaps_between([], [PAD], 1), {})
        self.assertEqual(gaps_between([PAD], [], 1), {})
        self.assertEqual(gaps_among([], 1), {})

    def test_sorting_loses_no_pair(self) -> None:
        """Eighty tracks at random places: all at once, and then two at a time."""
        chance = Random(7)
        tracks = [
            Shape.line([(x, y), (x + across, y + along)], width_mm)
            for x, y, across, along, width_mm in (
                (
                    *(chance.uniform(0, 30) for _ in range(2)),
                    *(chance.uniform(-5, 5) for _ in range(2)),
                    chance.uniform(0.1, 0.5),
                )
                for _ in range(80)
            )
        ]
        single = {
            (one, other): alone[0, 0]
            for one, other in combinations(range(len(tracks)), 2)
            if (alone := gaps_between([tracks[one]], [tracks[other]], 0.5))
        }
        self.assertGreater(len(single), 50)
        self.assertEqual(gaps_among(tracks, 0.5), single)

    def test_limit_forgives_one_thousandth(self) -> None:
        self.assertFalse(is_below(0.1495, 0.15))
        self.assertTrue(is_below(0.1485, 0.15))


if __name__ == "__main__":
    unittest.main()
