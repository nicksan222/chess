"""Check that an outline declaration becomes closed native ``Edge.Cuts`` loops.

The tests inspect the generated ``PCB_SHAPE`` objects and let KiCad join them into
a board with holes. They do not run KiCad's design-rule check.
"""

import importlib.util
import unittest
from typing import cast

from pcb.harness.base.pcbnew.outline import BoardOutline, Cutout
from pcb.harness.base.pcbnew.point import Point


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class RenderOutlineTest(unittest.TestCase):
    """Inspect native edge objects and their millimetre-derived corners."""

    def test_four_edge_cuts_segments_form_declared_rectangle(self) -> None:
        """Four ``Edge.Cuts`` segments meet at the declared rectangle corners."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.outline import render_outline

        board = pcbnew.BOARD()
        render_outline(board, BoardOutline(20, 10))
        edges = [cast(pcbnew.PCB_SHAPE, edge) for edge in board.GetDrawings()]
        # A four-sided closed perimeter must contain exactly four native segments.
        self.assertEqual(len(edges), 4)
        self.assertTrue(all(edge.GetLayer() == pcbnew.Edge_Cuts for edge in edges))
        corners = {
            (coordinate.x, coordinate.y)
            for edge in edges
            for coordinate in (edge.GetStart(), edge.GetEnd())
        }
        # The set proves both expected board extents and absence of a shifted origin.
        self.assertEqual(
            corners,
            {
                (0, 0),
                (pcbnew.FromMM(20), 0),
                (pcbnew.FromMM(20), pcbnew.FromMM(10)),
                (0, pcbnew.FromMM(10)),
            },
        )

    def test_opening_of_any_roundness_is_one_hole(self) -> None:
        """A slot or a circle has sides without a straight part."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.outline import render_outline

        for name, cutout, lines in (
            ("rounded rectangle", Cutout(Point(-3, 1.5), 9, 6, 1.5), 4),
            ("slot", Cutout(Point(0, 0), 9, 3.3, 1.65), 2),
            ("circle", Cutout(Point(4.1, -1.3), 3.3, 3.3, 1.65), 0),
        ):
            board = pcbnew.BOARD()
            render_outline(board, BoardOutline(20, 10, (cutout,)))
            edges = [cast(pcbnew.PCB_SHAPE, edge) for edge in board.GetDrawings()]
            arcs = [edge for edge in edges if edge.GetShape() == pcbnew.SHAPE_T_ARC]
            joined = pcbnew.SHAPE_POLY_SET()
            with self.subTest(name):
                self.assertEqual((len(edges), len(arcs)), (4 + lines + 4, 4))
                self.assertTrue(board.GetBoardPolygonOutlines(joined))
                self.assertEqual((joined.OutlineCount(), joined.HoleCount(0)), (1, 1))
