"""The drawn wires are as long as the bought ribbon and fold inside their own space."""

import unittest
from itertools import pairwise
from math import atan2, dist, pi

from cad.components.electronics.ribbon_path import (
    RibbonEnds,
    ribbon_path,
    screen_ribbon_path,
    strip_outline,
)
from shared import dimensions as d
from shared.components.display_ribbon import (
    DISPLAY_RIBBON_HOUSING_MM,
    DISPLAY_RIBBON_LENGTH_MM,
    DISPLAY_RIBBON_WIRE_DIAMETER_MM,
)
from shared.dimensions.layout_bodies import CONTRACT, ribbon_plugs

# Down out of one plug, level into the other, 80 mm further and 13 mm higher.
ENDS = RibbonEnds(start=(0.0, 7.0), end=(80.0, 20.0), lowest_z=4.0)


def length_mm(path: tuple[tuple[float, float], ...]) -> float:
    return sum(dist(a, b) for a, b in pairwise(path))


def turns(path: tuple[tuple[float, float], ...]) -> list[float]:
    """How far each piece turns against the one before it, as an angle below half a turn."""
    directions = [atan2(b[1] - a[1], b[0] - a[0]) for a, b in pairwise(path)]
    return [abs((b - a + pi) % (2.0 * pi) - pi) for a, b in pairwise(directions)]


class RibbonPathTest(unittest.TestCase):
    def test_it_uses_up_the_whole_length_between_its_ends(self) -> None:
        for length in (120.0, 150.0, 190.0):
            with self.subTest(length=length):
                path = ribbon_path(ENDS, length)
                self.assertEqual(path[0], ENDS.start)
                self.assertEqual(path[-1], ENDS.end)
                self.assertAlmostEqual(length_mm(path), length, delta=0.05)

    def test_it_leaves_both_plugs_straight(self) -> None:
        path = ribbon_path(ENDS, 150.0)
        (x0, z0), (x1, z1) = path[:2]
        self.assertAlmostEqual(x0, x1, delta=0.1)
        self.assertLess(z1, z0)
        self.assertAlmostEqual(path[-2][1], ENDS.end[1])
        self.assertLess(path[-2][0], ENDS.end[0])

    def test_it_never_bends_sharply(self) -> None:
        """No two neighbouring pieces turn by more than one step of an arc."""
        self.assertLess(max(turns(ribbon_path(ENDS, 150.0))), pi / 30.0)

    def test_its_layers_stay_apart(self) -> None:
        """Three layers of wires share the height between both ends evenly."""
        middle = ENDS.end[0] / 2.0
        crossings = sorted(
            round(a[1], 6)
            for a, b in pairwise(ribbon_path(ENDS, 150.0))
            if min(a[0], b[0]) <= middle < max(a[0], b[0])
        )
        self.assertEqual(crossings, [4.0, 12.0, 20.0])

    def test_a_ribbon_that_does_not_fit_is_refused(self) -> None:
        for length, message in ((95.0, "too short"), (260.0, "too long")):
            with (
                self.subTest(length=length),
                self.assertRaisesRegex(ValueError, message),
            ):
                ribbon_path(ENDS, length)
        with self.assertRaisesRegex(ValueError, "no room to bend"):
            ribbon_path(RibbonEnds((0.0, 4.0), (80.0, 20.0), 4.0), 150.0)


class StripOutlineTest(unittest.TestCase):
    def test_it_is_as_thick_as_asked_on_both_sides_of_the_path(self) -> None:
        outline = strip_outline(((0.0, 0.0), (5.0, 0.0), (10.0, 0.0)), 0.4)
        self.assertEqual({round(z, 6) for _, z in outline}, {-0.2, 0.2})
        self.assertEqual(len(outline), 6)


class ScreenRibbonTest(unittest.TestCase):
    """The path in the board, from the plug at the screen to the plug at J5."""

    def setUp(self) -> None:
        self.path = screen_ribbon_path()

    def test_all_of_the_bought_length_is_drawn_as_wire(self) -> None:
        """The housings take some of it, so the real slack is smaller than the drawn one."""
        self.assertAlmostEqual(
            length_mm(self.path), DISPLAY_RIBBON_LENGTH_MM, delta=0.05
        )

    def test_it_runs_from_the_mouth_of_one_plug_to_the_mouth_of_the_other(self) -> None:
        at_screen, at_board = ribbon_plugs(CONTRACT)
        for actual, expected in zip(
            (*self.path[0], *self.path[-1]),
            (
                at_screen.outline.centre_mm[0],
                at_screen.z_mm[0],
                at_board.outline.x0,
                sum(at_board.z_mm) / 2.0,
            ),
            strict=True,
        ):
            self.assertAlmostEqual(actual, expected)

    def test_the_wires_stay_in_their_reserve(self) -> None:
        outline = strip_outline(self.path, DISPLAY_RIBBON_WIRE_DIAMETER_MM)
        reserve, (low, high) = d.SCREEN_CABLE_RESERVE_MM, d.SCREEN_CABLE_RESERVE_Z_MM
        self.assertGreaterEqual(min(z for _, z in outline), low - 1e-9)
        self.assertLessEqual(max(z for _, z in outline), high)
        self.assertGreaterEqual(min(x for x, _ in outline), reserve.x0)
        self.assertLessEqual(max(x for x, _ in outline), reserve.x1 + 1e-9)

    def test_the_wires_fold_beside_the_plug_at_the_screen(self) -> None:
        """The plug reaches down into the reserve, and the upper layers go past it."""
        at_screen, _ = ribbon_plugs(CONTRACT)
        beside = at_screen.outline.x1 + DISPLAY_RIBBON_HOUSING_MM[1]
        above = [x for x, z in self.path if z > at_screen.z_mm[0]]
        self.assertGreater(min(above), beside)


if __name__ == "__main__":
    unittest.main()
