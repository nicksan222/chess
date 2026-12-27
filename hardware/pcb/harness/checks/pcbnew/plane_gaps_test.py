"""A slit inside the copper of one net is found, however KiCad came to leave it."""

import importlib.util
import unittest
from dataclasses import replace
from typing import TYPE_CHECKING

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    CopperLayer,
    Courtyard,
    LandPattern,
    Pad,
    PadKind,
    PadShape,
    Placement,
    Point,
)
from pcb.harness.base.pcbnew.layout import BoardLayout, Plane
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin

from .planes_test import DRILLED, saved_board

if TYPE_CHECKING:
    import pcbnew

NARROWEST_MM = 0.15
# With pads of 1.7 mm, 0.24 mm of plane is left between their clearances.
PITCH_MM = 2.54
SPLIT = (Point(-15, -9), Point(-0.05, -9), Point(-0.05, 9), Point(-15, 9))


def header(pitch_mm: float) -> LandPattern[Pin]:
    return LandPattern(
        Pin,
        tuple(
            Pad(
                pin,
                Point(x, 0),
                1.7,
                1.7,
                PadKind.THROUGH_HOLE,
                PadShape.CIRCLE,
                drill_mm=1.02,
            )
            for pin, x in ((Pin.A, -pitch_mm / 2), (Pin.B, pitch_mm / 2))
        ),
    )


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class PlaneGapsTest(unittest.TestCase):
    def board(
        self, *planes: Plane[Nets], pitch_mm: float = PITCH_MM, turned: float = 0
    ) -> "pcbnew.BOARD":
        """A header with both pins on another net than the planes, and one that joins."""
        circuit = Circuit(Nets, outline=BoardOutline(40, 20))
        circuit.layout = BoardLayout(copper_layers=6, planes=planes)
        definition = replace(
            DRILLED, courtyard=Courtyard(12, 3), land_pattern=header(pitch_mm)
        )
        for reference, x, second in (("J1", 0, Nets.POWER), ("J2", 13, Nets.GROUND)):
            circuit.place(
                BoardComponent,
                reference=reference,
                definition=definition,
                placement=Placement(x, 0, turned),
                purpose="puts two holes side by side",
                pins={Pin.A: Nets.POWER, Pin.B: second},
            )
        return saved_board(circuit)

    def plane(self, width_mm: float) -> Plane[Nets]:
        return Plane(
            Nets.GROUND,
            CopperLayer.INNER_1,
            clearance_mm=0.30,
            minimum_width_mm=width_mm,
        )

    def test_a_web_that_kicad_left_out_leaves_a_slit(self) -> None:
        """KiCad rounds off both halves of the web, and they end 0.02 mm apart."""
        from .plane_gaps import check_plane_gaps

        for turned in (0, 90):
            with (
                self.subTest(turned=turned),
                self.assertRaisesRegex(
                    ValueError, r"GND on inner_1 has a gap under 0\.15 mm .*\(-?0\.0"
                ),
            ):
                check_plane_gaps(
                    self.board(self.plane(0.25), turned=turned), NARROWEST_MM
                )

    def test_a_web_of_copper_is_no_gap(self) -> None:
        from .plane_gaps import check_plane_gaps

        check_plane_gaps(self.board(self.plane(0.20)), NARROWEST_MM)

    def test_two_pours_of_a_net_side_by_side_are_found(self) -> None:
        from .plane_gaps import check_plane_gaps

        left = replace(self.plane(0.20), polygon=SPLIT)
        for gap_mm, found in ((0.10, True), (0.30, False)):
            right = tuple(Point(gap_mm - 0.05 + 15 + at.x_mm, at.y_mm) for at in SPLIT)
            board = self.board(
                left, replace(left, polygon=right, priority=1), pitch_mm=9
            )
            with self.subTest(gap_mm=gap_mm):
                if found:
                    with self.assertRaisesRegex(ValueError, "GND on inner_1"):
                        check_plane_gaps(board, NARROWEST_MM)
                else:
                    check_plane_gaps(board, NARROWEST_MM)

    def test_the_limit_must_be_a_real_width(self) -> None:
        from .plane_gaps import check_plane_gaps

        board = self.board(self.plane(0.20))
        for width_mm in (0, -0.1, float("nan"), float("inf")):
            with self.subTest(width_mm=width_mm), self.assertRaises(ValueError):
                check_plane_gaps(board, width_mm)
