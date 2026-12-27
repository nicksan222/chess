"""Check that the path search stays out of openings and areas without copper."""

import importlib.util
import unittest
from itertools import pairwise
from typing import TYPE_CHECKING

from pcb.harness.base.geometry import Side
from pcb.harness.base.pcbnew.layout import (
    BoardLayout,
    Fiducial,
    Keepout,
    MountingHole,
)
from pcb.harness.base.pcbnew.outline import BoardOutline, Cutout
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.region import Region
from pcb.harness.base.pcbnew.render.board_test import Nets
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings

if TYPE_CHECKING:
    import pcbnew

OUTLINE = BoardOutline(60, 40, (Cutout(Point(-10, 0), 14, 10, 1.5),))
KEEPOUT = Keepout("Antenna", (5, -10, 15, 0))
SCREW = MountingHole("H1", Point(20, 10), 4.2, keepout_diameter_mm=11)
SETTINGS = RoutingSettings()


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class ClosedAreasTest(unittest.TestCase):
    @staticmethod
    def board(layout: BoardLayout[Nets]) -> "pcbnew.BOARD":
        """Only the edges and the areas: no part takes part in this check."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.outline import render_outline
        from pcb.harness.base.pcbnew.render.zones import render_rule_areas

        board = pcbnew.BOARD()
        board.SetCopperLayerCount(layout.copper_layers)
        render_outline(board, OUTLINE)
        render_rule_areas(board, layout, OUTLINE)
        return board

    def assert_closed_near(
        self, cells: set[tuple[int, int]], diameter_mm: float, *areas: Region
    ) -> None:
        """Compare every grid cell with the exact distance to all closed areas.

        Copper of this diameter keeps the edge clearance to the opening, may touch
        the other areas, and gets the router's own 0.02 mm of allowance.
        """
        from pcb.harness.base.pcbnew.render.units import drawing_point

        from .paths import position

        (opening,) = OUTLINE.cutouts
        for x in range(241):
            for y in range(161):
                point = drawing_point(position((x, y)), OUTLINE)
                room = min(
                    opening.distance(point) - SETTINGS.edge_clearance_mm,
                    *(area.distance(point) for area in areas),
                )
                margin = room - diameter_mm / 2 - 0.02
                # The grown polygon follows arcs to within a few micrometres.
                if abs(margin) > 0.005:
                    self.assertEqual((x, y) in cells, margin < 0, (x, y, margin))

    def test_grid_is_closed_exactly_where_copper_would_break_a_limit(self) -> None:
        import pcbnew

        from .paths import GridScan, blocked_cells

        layout: BoardLayout[Nets] = BoardLayout(
            copper_layers=4, keepouts=(KEEPOUT,), holes=(SCREW,)
        )
        layers = (pcbnew.F_Cu, pcbnew.In1_Cu)
        scan = GridScan(self.board(layout), 0, (0, 0, 240, 160), layers, SETTINGS)
        blocked, via_forbidden = blocked_cells(scan, frozenset())
        antenna, screw_head = (area.region for area in layout.clear_areas())
        track, via = SETTINGS.track_width_mm, SETTINGS.via_diameter_mm
        self.assert_closed_near(blocked[pcbnew.F_Cu], track, antenna, screw_head)
        self.assert_closed_near(blocked[pcbnew.In1_Cu], track, antenna)
        # A through via crosses the top layer, so the screw head closes it too.
        self.assert_closed_near(via_forbidden, via, antenna, screw_head)

    def test_small_window_sees_the_same_grid(self) -> None:
        """A search looks at part of the board; an area may only touch that part."""
        import pcbnew

        from .paths import GridScan, blocked_cells

        layout: BoardLayout[Nets] = BoardLayout(keepouts=(KEEPOUT,), holes=(SCREW,))
        board = self.board(layout)

        def closed(
            window: tuple[int, int, int, int],
        ) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
            scan = GridScan(board, 0, window, (pcbnew.F_Cu,), SETTINGS)
            blocked, via_forbidden = blocked_cells(scan, frozenset())
            return blocked[pcbnew.F_Cu], via_forbidden

        whole = closed((0, 0, 240, 160))
        for left in range(0, 240, 20):
            for top in range(0, 160, 20):
                window = (left, top, left + 19, top + 19)
                seen = tuple(
                    {
                        (x, y)
                        for x, y in cells
                        if left <= x <= left + 19 and top <= y <= top + 19
                    }
                    for cells in whole
                )
                with self.subTest(window=window):
                    self.assertEqual(closed(window), seen)

    def test_missing_or_open_edge_stops_the_search(self) -> None:
        """KiCad then finds no opening at all, and a track would cross each one."""
        import pcbnew

        from .paths import GridScan, blocked_cells

        for name, missing in (
            ("gap in the outer edge", slice(1)),
            ("gap in the opening", slice(-1, None)),
            ("no edge", slice(None)),
        ):
            board = self.board(BoardLayout())
            for edge in list(board.GetDrawings())[missing]:
                board.Remove(edge)
            scan = GridScan(board, 0, (0, 0, 240, 160), (pcbnew.F_Cu,), SETTINGS)
            with self.subTest(name), self.assertRaisesRegex(ValueError, "closed loops"):
                blocked_cells(scan, frozenset())

    def test_track_goes_round_an_opening_and_a_keepout(self) -> None:
        import pcbnew

        from pcb.harness.base.pcbnew.render.units import drawing_point, native_point

        from .paths import find_route, position

        board = self.board(BoardLayout(keepouts=(KEEPOUT,)))
        net = pcbnew.NETINFO_ITEM(board, "SIGNAL", board.GetNetCount())
        board.Add(net)
        start, end = Point(-25, -2), Point(25, -2)
        route = find_route(
            board,
            net,
            native_point(start, OUTLINE),
            native_point(end, OUTLINE),
            layers=(pcbnew.F_Cu,),
            allow_vias=False,
        )
        points = [drawing_point(position(node.cell), OUTLINE) for node in route.points]
        half_width = SETTINGS.track_width_mm / 2
        for a, b in pairwise(points):
            self.assertGreaterEqual(OUTLINE.track_margin(a, b), 0.5 + half_width)
            self.assertGreaterEqual(KEEPOUT.region().segment_distance(a, b), half_width)

    def test_area_that_forbids_nothing_leaves_the_grid_open(self) -> None:
        """A named area may only select a rule; it is not an obstacle."""
        import pcbnew

        from .paths import GridScan, blocked_cells

        mark = Fiducial("FID1", Point(20, 0), Side.TOP)
        board = self.board(BoardLayout(fiducials=(mark,)))
        scan = GridScan(board, 0, (180, 60, 220, 100), (pcbnew.F_Cu,), SETTINGS)
        blocked, via_forbidden = blocked_cells(scan, frozenset())
        self.assertTrue(blocked[pcbnew.F_Cu] and via_forbidden)
        for zone in board.Zones():
            zone.SetDoNotAllowTracks(False)
            zone.SetDoNotAllowVias(False)
        blocked, via_forbidden = blocked_cells(scan, frozenset())
        self.assertEqual((blocked, via_forbidden), ({pcbnew.F_Cu: set()}, set()))


if __name__ == "__main__":
    unittest.main()
