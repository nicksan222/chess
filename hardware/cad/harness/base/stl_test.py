"""A print file is judged by what it holds: a broken one never passes for a solid."""

import struct
import tempfile
import unittest
from collections.abc import Iterable, Iterator
from pathlib import Path

from .stl import Corner, StlSolid, Triangle


def box(low: Corner, high: Corner) -> Iterator[Triangle]:
    """Twelve triangles that look outwards."""
    (x0, y0, z0), (x1, y1, z1) = low, high
    for a, b, c, d in (
        ((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)),
        ((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)),
        ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)),
        ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)),
        ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)),
        ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)),
    ):
        yield (a, b, c)
        yield (a, c, d)


def turned_round(triangles: Iterable[Triangle]) -> tuple[Triangle, ...]:
    return tuple((c, b, a) for a, b, c in triangles)


BLOCK = tuple(box((0.0, 0.0, 0.0), (10.0, 20.0, 3.0)))


def stl_bytes(triangles: tuple[Triangle, ...]) -> bytes:
    """A binary STL, written by hand so that no exporter can hide a mistake."""
    body = b"".join(
        struct.pack("<12fH", 0.0, 0.0, 0.0, *a, *b, *c, 0) for a, b, c in triangles
    )
    return b"made by a test".ljust(80) + struct.pack("<I", len(triangles)) + body


class StlFileTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "part.stl"

    def test_a_file_is_read_back_as_it_was_written(self) -> None:
        self.path.write_bytes(stl_bytes(BLOCK))
        self.assertEqual(StlSolid.read(self.path).triangles, BLOCK)

    def test_a_cut_off_or_empty_file_is_refused(self) -> None:
        whole = stl_bytes(BLOCK)
        for content in (b"", whole[:60], whole[:-1], whole + b"\0", stl_bytes(())):
            with self.subTest(size=len(content)):
                self.path.write_bytes(content)
                with self.assertRaisesRegex(ValueError, "part.stl"):
                    StlSolid.read(self.path)


class StlSolidTest(unittest.TestCase):
    def test_a_block_has_its_size_volume_and_one_closed_shell(self) -> None:
        block = StlSolid(BLOCK)
        self.assertEqual(block.bounds_mm, ((0.0, 0.0, 0.0), (10.0, 20.0, 3.0)))
        self.assertEqual(block.size_mm, (10.0, 20.0, 3.0))
        self.assertAlmostEqual(block.volume_mm3, 600.0)
        self.assertEqual((block.open_edges, len(block.pieces)), (0, 1))
        self.assertEqual(block.faults((10.0, 20.0, 3.0)), ())

    def assert_refused(self, solid: StlSolid, reason: str) -> None:
        self.assertIn(reason, " / ".join(solid.faults((10.0, 20.0, 3.0))))

    def test_an_open_surface_is_refused(self) -> None:
        self.assert_refused(StlSolid(BLOCK[1:]), "3 open edges")

    def test_one_triangle_turned_round_is_refused(self) -> None:
        wrong = StlSolid((*turned_round(BLOCK[:1]), *BLOCK[1:]))
        self.assert_refused(wrong, "open edges")

    def test_a_surface_that_looks_inwards_is_refused(self) -> None:
        self.assert_refused(StlSolid(turned_round(BLOCK)), "no volume")

    def test_a_loose_piece_is_refused_unless_it_is_expected(self) -> None:
        pieces = StlSolid((*BLOCK, *box((4.0, 4.0, 1.0), (5.0, 5.0, 2.0))))
        self.assert_refused(pieces, "2 shells instead of 1")
        self.assertEqual(pieces.faults((10.0, 20.0, 3.0), shells=2), ())

    def test_a_layer_of_many_pieces_may_hold_no_sliver(self) -> None:
        """What rounding leaves along a cut is a piece without any height."""
        size = (30.0, 20.0, 3.0)
        layer = (*BLOCK, *box((20.0, 0.0, 0.0), (30.0, 20.0, 3.0)))
        self.assertEqual(StlSolid(layer).faults(size, shells=None), ())
        sliver = box((12.0, 0.0, 0.0), (18.0, 20.0, 0.00001))
        self.assertEqual(
            StlSolid((*layer, *sliver)).faults(size, shells=None),
            ("1 pieces lower than the others",),
        )

    def test_blocks_that_share_an_edge_are_refused(self) -> None:
        """No printer can make a wall that is a line."""
        touching = StlSolid((*BLOCK, *box((10.0, 20.0, 0.0), (12.0, 22.0, 3.0))))
        self.assertGreater(touching.open_edges, 0)

    def test_a_wrong_size_is_refused(self) -> None:
        block = StlSolid(BLOCK)
        self.assertEqual(block.faults((10.04, 20.0, 3.0)), ())
        self.assertIn("instead of", block.faults((10.06, 20.0, 3.0))[0])
        inches = StlSolid(tuple(box((0.0, 0.0, 0.0), (0.394, 0.787, 0.118))))
        self.assert_refused(inches, "instead of")

    def test_the_material_over_a_place_is_measured(self) -> None:
        """A groove from above and a pocket from below thin a plate."""
        stepped = StlSolid(
            (
                *box((0.0, 0.0, 0.0), (4.0, 4.0, 1.0)),
                *box((0.0, 0.0, 2.0), (2.0, 4.0, 2.5)),
            )
        )
        self.assertEqual(stepped.solid_heights(1.0, 1.0), ((0.0, 1.0), (2.0, 2.5)))
        self.assertEqual(stepped.solid_heights(3.0, 1.0), ((0.0, 1.0),))
        self.assertEqual(stepped.solid_heights(5.0, 1.0), ())
        self.assertEqual(stepped.thinnest_mm(((3.0, 1.0), (5.0, 1.0))), 1.0)
        self.assertEqual(stepped.thinnest_mm(((3.0, 1.0), (1.0, 1.0))), 0.5)

    def test_a_place_on_the_line_between_two_triangles_counts_once(self) -> None:
        block = StlSolid(tuple(box((0.0, 0.0, 0.0), (10.0, 10.0, 3.0))))
        for place in ((5.0, 5.0), (2.0, 2.0), (0.0, 0.0), (7.5, 0.0)):
            with self.subTest(place=place):
                self.assertEqual(block.solid_heights(*place), ((0.0, 3.0),))


if __name__ == "__main__":
    unittest.main()
