"""A fan-out must clear the land it starts from, however the part is turned."""

from __future__ import annotations

import importlib.util
import unittest
from dataclasses import replace
from typing import cast

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    Courtyard,
    LandPattern,
    Pad,
    Placement,
    Point,
    RoutingPlan,
    Side,
)
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board

from .settings import RoutingSettings

SAMPLE = cast(BoardComponent[Pin], sample_board().components()[0]).definition
# Long, thin lands that point away from the part, as on an SOIC.
LONG = replace(
    SAMPLE,
    courtyard=Courtyard(8, 2),
    land_pattern=LandPattern(
        Pin,
        (Pad(Pin.A, Point(-2, 0), 2.4, 0.6), Pad(Pin.B, Point(2, 0), 2.4, 0.6)),
    ),
)


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class TurnedPartTest(unittest.TestCase):
    @staticmethod
    def gaps_mm(degrees: float, side: Side) -> set[float]:
        """The distance from each power via to the land that it serves."""
        import pcbnew

        from ..render.board import render_board
        from .run import route

        circuit = Circuit(Nets, outline=BoardOutline(30, 30))
        circuit.place(
            BoardComponent,
            reference="U1",
            definition=LONG,
            placement=Placement(0, 0, degrees, side),
            purpose="fan-out fixture",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
        route(circuit, RoutingPlan("U1", tuple(Nets), (), ()), RoutingSettings())
        board = render_board(circuit)
        (footprint,) = board.GetFootprints()
        lands = {pad.GetNetname(): pad for pad in footprint.Pads()}
        gaps: set[float] = set()
        for via in board.GetTracks():
            if isinstance(via, pcbnew.PCB_VIA):
                land = lands[via.GetNetname()].GetEffectiveShape(footprint.GetLayer())
                shape = via.GetEffectiveShape(footprint.GetLayer())
                touching = shape.Collide(land, 0)
                gaps.add(0 if touching else pcbnew.ToMM(shape.GetClearance(land)))
        return gaps

    def test_a_power_via_stands_clear_of_its_land(self) -> None:
        for side in Side:
            for degrees in (0, 90, 180, 270):
                with self.subTest(side=side, degrees=degrees):
                    (gap,) = self.gaps_mm(degrees, side)
                    self.assertAlmostEqual(gap, 0.2, places=3)

    def test_a_slanted_land_is_cleared_too(self) -> None:
        for degrees in (30, 45, 60):
            with self.subTest(degrees=degrees):
                self.assertGreater(min(self.gaps_mm(degrees, Side.TOP)), 0.1)


if __name__ == "__main__":
    unittest.main()
