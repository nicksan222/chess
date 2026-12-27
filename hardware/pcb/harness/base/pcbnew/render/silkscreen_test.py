"""Check that printed text and marks end up where a person looks for them."""

import importlib.util
import unittest

from pcb.harness.base.geometry import Side
from pcb.harness.base.pcbnew.layout import Label, Line
from pcb.harness.base.pcbnew.outline import BoardOutline, Cutout
from pcb.harness.base.pcbnew.point import Point


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class RenderLabelTest(unittest.TestCase):
    outline = BoardOutline(40, 40)

    def first_letter(self, side: Side, rotation_degrees: float) -> tuple[int, int]:
        """The direction from the text's centre to its first letter, seen from above.

        Next to dashes, the L fills by far the largest box.
        """
        import pcbnew

        from pcb.harness.base.pcbnew.render.silkscreen import render_label

        board = pcbnew.BOARD()
        label = Label(
            "L------", Point(0, 0), side=side, rotation_degrees=rotation_degrees
        )
        render_label(board, label, self.outline)
        (text,) = board.GetDrawings()
        assert isinstance(text, pcbnew.PCB_TEXT)
        self.assertEqual(text.IsMirrored(), side is Side.BOTTOM)
        drawn = pcbnew.SHAPE_POLY_SET()
        text.TransformTextToPolySet(drawn, 0, 1000, pcbnew.ERROR_INSIDE)
        boxes: list[tuple[int, float, float]] = []
        for index in range(drawn.OutlineCount()):
            chain = drawn.Outline(index)
            points = [chain.CPoint(number) for number in range(chain.PointCount())]
            across = sorted(point.x for point in points)
            along = sorted(point.y for point in points)
            boxes.append(
                (
                    (across[-1] - across[0]) * (along[-1] - along[0]),
                    (across[0] + across[-1]) / 2,
                    (along[0] + along[-1]) / 2,
                )
            )
        _, x, y = max(boxes)
        middle, three_mm = text.GetPosition(), pcbnew.FromMM(3)
        return round((x - middle.x) / three_mm), round((middle.y - y) / three_mm)

    def test_text_reads_normally_from_its_own_side(self) -> None:
        """The back is seen with left and right swapped, up stays up."""
        right, left, down, up = (1, 0), (-1, 0), (0, -1), (0, 1)
        for side, starts in (
            (Side.TOP, (left, down, right, up)),
            (Side.BOTTOM, (right, down, left, up)),
        ):
            for quarter, start in enumerate(starts):
                with self.subTest(side=side, degrees=90 * quarter):
                    self.assertEqual(self.first_letter(side, 90 * quarter), start)

    def test_text_needs_ink_and_a_direction(self) -> None:
        import pcbnew

        from pcb.harness.base.pcbnew.render.silkscreen import render_label

        center = Point(0, 0)
        for label in (
            Label("", center),
            Label(" ", center),
            Label("A", center, height_mm=0),
            Label("A", center, width_mm=float("nan")),
            Label("A", center, rotation_degrees=float("inf")),
        ):
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "label"):
                render_label(pcbnew.BOARD(), label, self.outline)

    def test_legend_that_nobody_would_see_is_rejected(self) -> None:
        """KiCad reports ink across an edge, but not ink with no board under it."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.silkscreen import render_label, render_line

        outline = BoardOutline(40, 40, (Cutout(Point(-10, 0), 14, 10, 1.5),))
        for name, center in (("opening", Point(-10, 0)), ("outside", Point(0, 21))):
            with self.subTest(name), self.assertRaisesRegex(ValueError, "on the board"):
                render_label(pcbnew.BOARD(), Label("LOST", center), outline)
        for name, start, end in (
            ("across the opening", Point(-19, 0), Point(0, 0)),
            ("over the edge", Point(15, 0), Point(25, 0)),
        ):
            with self.subTest(name), self.assertRaisesRegex(ValueError, "on the board"):
                render_line(pcbnew.BOARD(), Line(start, end), outline)

    def test_line_is_drawn_on_its_side_and_needs_length(self) -> None:
        import pcbnew

        from pcb.harness.base.pcbnew.render.silkscreen import render_line

        board = pcbnew.BOARD()
        start, end = Point(0, 0), Point(5, 0)
        render_line(board, Line(start, end), self.outline)
        render_line(board, Line(start, end, side=Side.BOTTOM), self.outline)
        self.assertEqual(
            {item.GetLayer() for item in board.GetDrawings()},
            {pcbnew.F_SilkS, pcbnew.B_SilkS},
        )
        with self.assertRaisesRegex(ValueError, "distinct endpoints"):
            render_line(board, Line(start, start), self.outline)


if __name__ == "__main__":
    unittest.main()
