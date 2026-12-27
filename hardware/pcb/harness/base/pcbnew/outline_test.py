"""Contract tests for a centred rectangular board edge and its openings.

The assertions cover dimension validation, rotated courtyard containment and
copper margins; they do not inspect native ``Edge.Cuts`` graphics or
manufacturing DRC.
"""

import unittest

from pcb.harness import Courtyard, Placement
from pcb.harness.base.geometry import Side
from pcb.harness.base.pcbnew.outline import BoardOutline, Cutout
from pcb.harness.base.pcbnew.point import Point

WINDOW = Cutout(Point(-2.5, 0), 87, 58, 1.5)


class BoardOutlineTest(unittest.TestCase):
    def test_non_numeric_dimension_is_rejected_cleanly(self) -> None:
        """An invalid dimension cannot leak into rotated containment math."""
        with self.assertRaisesRegex(ValueError, "dimensions"):
            BoardOutline("wide", 10)  # type: ignore[arg-type]

    def test_rejects_zero_width(self) -> None:
        """An edge with zero width cannot describe a physical rectangle.

        The assertion proves the public error is raised for this invalid input.
        It does not cover negative or non-finite dimensions.
        """
        with self.assertRaisesRegex(ValueError, "positive"):
            BoardOutline(0, 20)

    def test_rotated_courtyard_must_stay_inside_board(self) -> None:
        """Containment accounts for rotation and rejects a crossing edge.

        The assertions prove one rotated courtyard fits and one translated copy
        does not. They do not prove clearance from neighbouring parts or the
        exact shape of KiCad's generated courtyard graphics.
        """
        outline = BoardOutline(20, 10)
        # A 90-degree rotation swaps the courtyard's 8 mm and 2 mm extents.
        # This proves the rotated 2 mm horizontal by 8 mm vertical box fits.
        self.assertTrue(outline.contains(Placement(0, 0, 90), Courtyard(8, 2)))
        # This proves a 9.1 mm centre offset leaves the rotated box beyond x=10.
        self.assertFalse(outline.contains(Placement(9.1, 0, 90), Courtyard(8, 2)))

    def test_overhang_moves_the_limit_past_the_outer_edge(self) -> None:
        """A connector may reach past the edge by its declared amount, no more."""
        outline = BoardOutline(20, 10)
        at_edge = Placement(0, -3.8)
        self.assertFalse(outline.contains(at_edge, Courtyard(9, 3)))
        self.assertTrue(outline.contains(at_edge, Courtyard(9, 3), 0.3))
        self.assertFalse(outline.contains(Placement(0, -3.9), Courtyard(9, 3), 0.3))


class CutoutTest(unittest.TestCase):
    """An opening has no board under it, for parts and copper alike."""

    def test_part_over_an_opening_is_outside_the_board(self) -> None:
        outline = BoardOutline(320, 400, (WINDOW,))
        part = Courtyard(4, 2)
        for name, placement, fits in (
            ("inside", Placement(0, 0), False),
            ("across the side", Placement(41, 0), False),
            ("touching the side", Placement(43, 0), True),
            ("clear", Placement(50, 0), True),
            ("larger than the opening", Placement(-2.5, 0), False),
        ):
            with self.subTest(name):
                courtyard = Courtyard(100, 70) if name.startswith("larger") else part
                self.assertIs(outline.contains(placement, courtyard), fits)

    def test_overhang_never_reaches_over_an_opening(self) -> None:
        outline = BoardOutline(320, 400, (WINDOW,))
        self.assertFalse(outline.contains(Placement(42.9, 0), Courtyard(4, 2), 0.3))

    def test_bottom_part_turns_the_other_way_seen_from_above(self) -> None:
        """A long part at 30 degrees misses an opening on one side of the board only."""
        outline = BoardOutline(60, 60, (Cutout(Point(8, 5), 4, 4, 1),))
        slim = Courtyard(24, 1)
        self.assertFalse(outline.contains(Placement(0, 0, 30), slim))
        self.assertTrue(outline.contains(Placement(0, 0, 30, Side.BOTTOM), slim))

    def test_copper_margin_is_the_nearest_edge_or_opening(self) -> None:
        outline = BoardOutline(320, 400, (WINDOW,))
        self.assertAlmostEqual(outline.copper_margin(Point(159, 0)), 1)
        self.assertAlmostEqual(outline.copper_margin(Point(42, 0)), 1)
        self.assertAlmostEqual(outline.copper_margin(Point(40, 0)), -1)
        self.assertAlmostEqual(outline.copper_margin(Point(0, 201)), -1)
        self.assertAlmostEqual(BoardOutline(20, 10).copper_margin(Point(0, 0)), 5)

    def test_track_margin_sees_an_opening_between_two_clear_ends(self) -> None:
        outline = BoardOutline(320, 400, (WINDOW,))
        crossing = outline.track_margin(Point(-60, 0), Point(60, 0))
        self.assertLess(crossing, 0)
        passing = outline.track_margin(Point(-60, 30), Point(60, 30))
        self.assertAlmostEqual(passing, 1, places=5)
        leaving = outline.track_margin(Point(100, 0), Point(161, 0))
        self.assertAlmostEqual(leaving, -1)

    def test_opening_needs_a_radius_the_cutter_can_make(self) -> None:
        with self.assertRaisesRegex(ValueError, "corner radius"):
            Cutout(Point(0, 0), 10, 10, 0)

    def test_opening_must_leave_material_all_round(self) -> None:
        for x in (8, 5):
            with (
                self.subTest(x=x),
                self.assertRaisesRegex(ValueError, "leave material"),
            ):
                BoardOutline(20, 10, (Cutout(Point(x, 0), 10, 5, 1),))

    def test_openings_must_not_overlap_or_touch(self) -> None:
        """KiCad cannot tell which side of a shared edge is board."""
        first = Cutout(Point(-3, 0), 5, 5, 1)
        for x in (1, 2, 2 + 1e-7):
            with (
                self.subTest(x=x),
                self.assertRaisesRegex(ValueError, "must not overlap or touch"),
            ):
                BoardOutline(20, 10, (first, Cutout(Point(x, 0), 5, 5, 1)))
        BoardOutline(20, 10, (first, Cutout(Point(2.5, 0), 5, 5, 1)))
