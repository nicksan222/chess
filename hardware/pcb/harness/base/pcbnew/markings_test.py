"""Check package marks before they are drawn on a board."""

import unittest
from enum import StrEnum

from pcb.harness.base.pcbnew.markings import PackageMarkings, body_outline
from pcb.harness.base.pcbnew.pad import Pad, PadShape
from pcb.harness.base.pcbnew.point import Point


class Pin(StrEnum):
    A = "1"
    B = "2"


def lands(*, mask_margin_mm: float | None = None) -> tuple[Pad[Pin], ...]:
    """Two pads that stick out left and right of a 3 x 2 mm body."""
    return tuple(
        Pad(pin, Point(x, 0), 1, 1, solder_mask_margin_mm=mask_margin_mm)
        for pin, x in ((Pin.A, -1.5), (Pin.B, 1.5))
    )


def total_length(strokes: tuple[tuple[Point, Point], ...]) -> float:
    return sum(
        abs(end.x_mm - start.x_mm) + abs(end.y_mm - start.y_mm)
        for start, end in strokes
    )


class BodyOutlineTest(unittest.TestCase):
    def test_outline_without_pads_is_a_closed_rectangle_around_the_body(self) -> None:
        strokes = body_outline((3, 2), ())
        self.assertEqual(len(strokes), 4)
        for (_, end), (start, _) in zip(
            strokes, (*strokes[1:], strokes[0]), strict=True
        ):
            self.assertEqual(end, start)
        # The stroke runs just outside the body, so the fitted part does not hide it.
        self.assertGreater(min(abs(start.y_mm) for start, _ in strokes), 1)

    def test_outline_stops_before_each_pad(self) -> None:
        """Ink on a pad would keep solder off it."""
        strokes = body_outline((3, 2), lands())
        self.assertEqual(len(strokes), 6)
        for start, end in strokes:
            if start.x_mm == end.x_mm:
                self.assertGreater(min(abs(start.y_mm), abs(end.y_mm)), 0.5)

    def test_wider_mask_opening_leaves_a_wider_gap(self) -> None:
        self.assertLess(
            total_length(body_outline((3, 2), lands(mask_margin_mm=0.2))),
            total_length(body_outline((3, 2), lands())),
        )

    def test_side_fully_covered_by_pads_is_left_out(self) -> None:
        wide = (Pad(Pin.A, Point(0, 1), 9, 1),)
        strokes = body_outline((3, 2), wide)
        self.assertTrue(all(start.y_mm < 0 or end.y_mm < 0 for start, end in strokes))
        self.assertTrue(
            all(max(start.y_mm, end.y_mm) < 0.5 for start, end in strokes), strokes
        )

    def test_small_pad_inside_the_gap_of_a_large_one_changes_nothing(self) -> None:
        large = Pad(Pin.A, Point(0, 1), 2, 1)
        small = Pad(Pin.B, Point(-0.5, 1), 0.2, 1)
        self.assertEqual(
            body_outline((3, 2), (large, small)), body_outline((3, 2), (large,))
        )

    def test_rest_that_would_print_as_a_dot_is_left_out(self) -> None:
        """The left side of the body is 2.45 mm long, 0.1 mm more than the gap."""
        nearly = (Pad(Pin.A, Point(-1.5, -0.05), 1, 1.9),)
        strokes = body_outline((3, 2), nearly)
        self.assertFalse(
            any(start.x_mm < -1.5 and end.x_mm < -1.5 for start, end in strokes),
            strokes,
        )

    def test_custom_pad_uses_its_polygon(self) -> None:
        """The polygon of a custom pad can reach far past its anchor."""
        anchor = Pad(
            Pin.A,
            Point(0, 0),
            0.2,
            0.2,
            shape=PadShape.CUSTOM,
            polygon=(Point(-0.1, -0.1), Point(0.1, -0.1), Point(0, 3)),
        )
        self.assertEqual(len(body_outline((3, 2), (anchor,))), 5)


class PackageMarkingsTest(unittest.TestCase):
    def test_marks_beside_the_pads_are_accepted(self) -> None:
        PackageMarkings(
            pin_one=Point(-1.5, 1), polarity=Point(1.5, 1.4)
        ).require_clear_of(lands())

    def test_mark_on_a_pad_is_rejected(self) -> None:
        for name, marks in (
            ("pin 1 mark", PackageMarkings(pin_one=Point(-1.5, 0.7))),
            ("polarity mark", PackageMarkings(polarity=Point(1.5, 0.9))),
        ):
            with self.subTest(name), self.assertRaisesRegex(ValueError, name):
                marks.require_clear_of(lands())

    def test_mask_opening_counts_as_part_of_the_pad(self) -> None:
        marks = PackageMarkings(pin_one=Point(-1.5, 1))
        with self.assertRaisesRegex(ValueError, "pin 1 mark"):
            marks.require_clear_of(lands(mask_margin_mm=0.3))
