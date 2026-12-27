"""The drawn screen cable is as long as the bought one and hangs in its own space."""

import unittest
from itertools import pairwise
from math import atan2, dist, pi

from cad.components.electronics.cable_path import (
    CableEnds,
    cable_path,
    screen_cable_path,
    strip_outline,
)
from shared import dimensions as d
from shared.components.display_cable import DISPLAY_CABLE_LENGTH_MM

ENDS = CableEnds(start=(0.0, 20.0), end=(30.0, 18.0), straight_mm=8.0)


def length_mm(path: tuple[tuple[float, float], ...]) -> float:
    return sum(dist(a, b) for a, b in pairwise(path))


class CablePathTest(unittest.TestCase):
    def test_it_uses_up_the_whole_length_between_its_ends(self) -> None:
        for length in (45.0, 50.0, 60.0):
            with self.subTest(length=length):
                path = cable_path(ENDS, length)
                self.assertEqual((path[0], path[-1]), (ENDS.start, ENDS.end))
                self.assertAlmostEqual(length_mm(path), length, delta=0.02)

    def test_it_never_bends_sharply(self) -> None:
        """No two neighbouring pieces turn by more than one step of an arc."""
        path = cable_path(ENDS, 50.0)
        directions = [atan2(b[1] - a[1], b[0] - a[0]) for a, b in pairwise(path)]
        for before, after in pairwise(directions):
            self.assertLess(abs(after - before), pi / 30.0)

    def test_an_end_stays_straight_where_it_is_stiffened(self) -> None:
        path = cable_path(ENDS, 50.0)
        for x, z in path:
            if x <= ENDS.start[0] + ENDS.straight_mm:
                self.assertAlmostEqual(z, ENDS.start[1])
            if x >= ENDS.end[0] - ENDS.straight_mm:
                self.assertAlmostEqual(z, ENDS.end[1])

    def test_a_cable_that_cannot_reach_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "too short"):
            cable_path(ENDS, 36.0)
        with self.assertRaisesRegex(ValueError, "no room to bend"):
            cable_path(CableEnds((0.0, 20.0), (15.0, 18.0), 8.0), 50.0)


class StripOutlineTest(unittest.TestCase):
    def test_it_is_as_thick_as_asked_on_both_sides_of_the_path(self) -> None:
        outline = strip_outline(((0.0, 0.0), (5.0, 0.0), (10.0, 0.0)), 0.4)
        self.assertEqual({round(z, 6) for _, z in outline}, {-0.2, 0.2})
        self.assertEqual(len(outline), 6)


class ScreenCableTest(unittest.TestCase):
    """The path in the board, between the module's slot and the board's connector."""

    def setUp(self) -> None:
        self.path = screen_cable_path()

    def test_it_is_the_bought_cable(self) -> None:
        self.assertAlmostEqual(
            length_mm(self.path), DISPLAY_CABLE_LENGTH_MM, delta=0.02
        )

    def test_the_slack_stays_in_its_reserve(self) -> None:
        low, high = d.SCREEN_CABLE_RESERVE_Z_MM
        reserve = d.SCREEN_CABLE_RESERVE_MM
        self.assertGreater(min(z for _, z in self.path), low)
        hanging = [x for x, z in self.path if z < high and x <= reserve.x1]
        self.assertGreater(min(hanging), reserve.x0)
        # Past the reserve is the connector, which the cable enters level.
        plugged = {round(z, 6) for x, z in self.path if x > reserve.x1}
        self.assertEqual(len(plugged), 1)

    def test_what_rises_above_the_reserve_lies_in_the_board_opening(self) -> None:
        above = [x for x, z in self.path if z >= d.SCREEN_CABLE_RESERVE_Z_MM[1]]
        self.assertGreater(len(above), 0)
        self.assertLess(max(above), d.PCB_SCREEN_OPENING_MM.x1 - 0.5)


if __name__ == "__main__":
    unittest.main()
