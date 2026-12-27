"""Planes may share a net; a plane in pieces must be declared and explained."""

import importlib.util
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, cast

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    CopperLayer,
    LandPattern,
    Net,
    Pad,
    PadKind,
    Placement,
    Point,
    Trace,
)
from pcb.harness.base.pcbnew.design_rules import RuleArea
from pcb.harness.base.pcbnew.layout import BoardLayout, Plane
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board

if TYPE_CHECKING:
    import pcbnew

DRILLED = replace(
    cast(BoardComponent[Pin], sample_board().components()[0]).definition,
    land_pattern=LandPattern(
        Pin,
        tuple(
            Pad(pin, Point(x, 0), 1.4, 1.4, kind=PadKind.THROUGH_HOLE, drill_mm=0.8)
            for pin, x in ((Pin.A, -1.1), (Pin.B, 1.1))
        ),
    ),
)
PLANES = (
    Plane(Nets.GROUND, CopperLayer.INNER_1),
    Plane(Nets.POWER, CopperLayer.INNER_2),
    Plane(Nets.GROUND, CopperLayer.INNER_4),
)


def cut(x: float, span: tuple[float, float] = (-9, 9)) -> Trace[Nets]:
    """A power track that runs up through the first ground plane."""
    return Trace(
        Nets.POWER, Point(x, span[0]), Point(x, span[1]), CopperLayer.INNER_1, 0.31
    )


def saved_board[BoardNet: Net](
    circuit: Circuit[BoardNet], filled: tuple[int, ...] | None = None
) -> "pcbnew.BOARD":
    """Save a circuit's board, load it again and fill its planes.

    KiCad only fills the zones of a board that came from a file. ``filled`` picks
    planes by their position in the layout; without it, all are filled.
    """
    import pcbnew

    from pcb.harness.base.pcbnew.render.board import render_board

    with tempfile.TemporaryDirectory() as directory:
        path = str(Path(directory) / "fixture.kicad_pcb")
        pcbnew.SaveBoard(path, render_board(circuit))
        board = pcbnew.LoadBoard(path)
    zones = tuple(board.Zones())
    if filled is not None:
        zones = tuple(zones[index] for index in filled)
    if zones:
        pcbnew.ZONE_FILLER(board).Fill(zones)
    return board


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class PlanesTest(unittest.TestCase):
    def circuit(self, *tracks: Trace[Nets]) -> Circuit[Nets]:
        """Two drilled parts, one on either side, on two ground planes."""
        circuit = Circuit(Nets, outline=BoardOutline(40, 20))
        circuit.layout = BoardLayout(copper_layers=6, planes=PLANES)
        for reference, x in (("U1", -12), ("U2", 12)):
            circuit.place(
                BoardComponent,
                reference=reference,
                definition=DRILLED,
                placement=Placement(x, 0),
                purpose="reaches every plane",
                pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
            )
        for track in tracks:
            circuit.trace(track)
        return circuit

    def board(self, *tracks: Trace[Nets]) -> "pcbnew.BOARD":
        return saved_board(self.circuit(*tracks))

    def test_a_net_may_have_several_whole_planes(self) -> None:
        from .planes import check_planes
        from .routing import require_routed_copper

        board = self.board(cut(0, (-9, 0)))
        check_planes(board)
        require_routed_copper(board, ("GND", "+3V3"))

    def test_a_plane_cut_in_two_is_found(self) -> None:
        from .planes import check_planes

        with self.assertRaisesRegex(
            ValueError, r"GND plane on inner_1 is in 2 pieces, 1 declared: \("
        ):
            check_planes(self.board(cut(0)))

    def test_the_smallest_piece_is_named_first(self) -> None:
        from .planes import check_planes

        for x, first in ((10, r"\(1\d\."), (-10, r"\(-1\d\.")):
            with (
                self.subTest(x=x),
                self.assertRaisesRegex(ValueError, f"1 declared: {first}"),
            ):
                check_planes(self.board(cut(x)))

    def test_a_declared_split_must_match(self) -> None:
        from .planes import SplitPlane, check_planes

        split = SplitPlane(Nets.GROUND, CopperLayer.INNER_1, 2, "test of a split")
        check_planes(self.board(cut(0)), (split,))
        with self.assertRaisesRegex(ValueError, "in 1 pieces, 2 declared"):
            check_planes(self.board(), (split,))
        with self.assertRaisesRegex(ValueError, "in 2 pieces, 3 declared"):
            check_planes(self.board(cut(0)), (replace(split, pieces=3),))
        with self.assertRaisesRegex(ValueError, "do not exist"):
            check_planes(self.board(), (replace(split, layer=CopperLayer.TOP),))
        with self.assertRaisesRegex(ValueError, "one split declaration"):
            check_planes(self.board(), (split, split))

    def test_a_split_needs_a_reason(self) -> None:
        from .planes import SplitPlane

        for pieces, reason in ((1, "one piece is no split"), (2, " ")):
            with self.subTest(pieces=pieces), self.assertRaises(ValueError):
                SplitPlane(Nets.GROUND, CopperLayer.INNER_1, pieces, reason)

    def test_pieces_that_a_pad_joins_are_one(self) -> None:
        """The cut stops at a ground pin, whose spokes reach both sides."""
        from .planes import check_planes

        x, end = 12 + 1.1, 0.7 + 0.31 / 2 + 0.3
        board = self.board(cut(x, (-9, -end)), cut(x, (end, 9)))
        ground = next(zone for zone in board.Zones() if zone.GetNetname() == "GND")
        self.assertEqual(ground.GetFilledPolysList(ground.GetLayer()).OutlineCount(), 2)
        check_planes(board)

    def test_copper_that_the_fill_does_not_reach_is_no_piece(self) -> None:
        """The track runs between the plane's edge and the board's."""
        from .planes import check_planes

        aside = Trace(
            Nets.GROUND, Point(-5, 9.6), Point(5, 9.6), CopperLayer.INNER_1, 0.31
        )
        check_planes(self.board(aside))

    def test_overlapping_planes_draw_one_shape(self) -> None:
        from .planes import check_planes

        circuit = self.circuit()
        inner = replace(PLANES[0], inset_mm=3)
        circuit.layout = replace(circuit.layout, planes=(*PLANES, inner))
        check_planes(saved_board(circuit))

    def test_a_rule_area_is_no_plane(self) -> None:
        """Generation draws the areas before it fills and judges the planes."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board
        from pcb.harness.base.pcbnew.render.fill import fill_planes
        from pcb.harness.base.pcbnew.render.rule_area import draw_rule_areas

        from .planes import check_planes

        circuit = self.circuit()
        areas = tuple(
            RuleArea(name, (left, -5, left + 6, 5), 0.2, 0.2, 0.6, 0.3)
            for name, left in (("Left", -8), ("Right", 2))
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture.kicad_pcb"
            pcbnew.SaveBoard(str(path), render_board(circuit))
            draw_rule_areas(circuit, areas, path)
            fill_planes(path)
            board = pcbnew.LoadBoard(str(path))
        self.assertEqual(sum(zone.GetIsRuleArea() for zone in board.Zones()), 2)
        check_planes(board)

    def test_an_empty_plane_is_not_a_plane(self) -> None:
        from pcb.harness.base.spice.render.program import SimulationUnavailable

        from .planes import check_planes
        from .routing import require_routed_copper

        board = saved_board(self.circuit(cut(0, (-9, 0))), ())
        with self.assertRaisesRegex(ValueError, "in 0 pieces, 1 declared: no copper"):
            check_planes(board)
        with self.assertRaisesRegex(SimulationUnavailable, "no filled GND plane"):
            require_routed_copper(board, ("GND",))

    def test_every_plane_of_a_net_must_be_filled(self) -> None:
        from pcb.harness.base.spice.render.program import SimulationUnavailable

        from .routing import require_routed_copper

        circuit = self.circuit(cut(0, (-9, 0)))
        for filled in ((0,), (2,)):
            board = saved_board(circuit, filled)
            with (
                self.subTest(filled=filled),
                self.assertRaisesRegex(SimulationUnavailable, "no filled GND plane"),
            ):
                require_routed_copper(board, ("GND",))


if __name__ == "__main__":
    unittest.main()
