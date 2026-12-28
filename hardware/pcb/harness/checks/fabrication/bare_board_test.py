"""Copper that touches is one piece, and only a plated hole joins two layers."""

import unittest

from pcb.harness.base.geometry import Side

from .bare_board import BareBoard
from .shapes import Shape

LEFT, RIGHT = Shape.disc((0, 0), 1), Shape.disc((5, 0), 1)


def track(start_mm: float, end_mm: float, width_mm: float = 0.25) -> Shape:
    return Shape.line([(start_mm, 0), (end_mm, 0)], width_mm)


class BareBoardTest(unittest.TestCase):
    def test_track_joins_the_pads_that_it_reaches(self) -> None:
        for name, end_mm, count in (
            ("into the pad", 5, 1),
            ("one thousandth into the pad", 4.376, 1),
            ("up to the edge of the pad", 4.375, 1),
            ("one thousandth short", 4.374, 2),
        ):
            with self.subTest(name):
                board = BareBoard.joined([[LEFT, RIGHT, track(0, end_mm)]], [])
                self.assertEqual(len(set(board.pieces[0])), count)

    def test_joints_carry_on_from_shape_to_shape(self) -> None:
        chain = [track(start, start + 1) for start in range(20)]
        board = BareBoard.joined([[*chain[::2], *chain[1::2], track(30, 31)]], [])
        self.assertEqual(len(set(board.pieces[0])), 2)

    def test_only_a_plated_hole_joins_two_layers(self) -> None:
        layers = [[LEFT], [RIGHT], [track(0, 5)]]
        apart = BareBoard.joined(layers, [])
        self.assertEqual(len({*apart.pieces[0], *apart.pieces[1]}), 2)
        one_hole = BareBoard.joined(layers, [Shape.disc((0, 0), 0.3)])
        self.assertEqual(one_hole.pieces[0][0], one_hole.pieces[2][0])
        self.assertNotEqual(one_hole.pieces[0][0], one_hole.pieces[1][0])
        both = BareBoard.joined(
            layers, [Shape.disc((0, 0), 0.3), Shape.disc((5, 0), 0.3)]
        )
        self.assertEqual(len({piece for layer in both.pieces for piece in layer}), 1)

    def test_place_finds_the_copper_that_covers_it(self) -> None:
        board = BareBoard.joined([[LEFT], [RIGHT]], [])
        top, bottom = board.outer_layer(Side.TOP), board.outer_layer(Side.BOTTOM)
        self.assertEqual(
            board.pieces_at(top, [(0, 0), (0.4, 0), (5, 0)]),
            [board.pieces[0][0], board.pieces[0][0], None],
        )
        self.assertEqual(board.pieces_at(bottom, [(5, 0)]), [board.pieces[1][0]])


if __name__ == "__main__":
    unittest.main()
