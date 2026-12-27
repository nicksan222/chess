"""The routing picture must show every layer that carries tracks, and no other."""

import shutil
import subprocess
import tempfile
import unittest
import zlib
from pathlib import Path

from pcb.harness import BoardOutline, Circuit, Net, Side
from pcb.harness.base.pcbnew.layout import BoardLayout, Plane
from pcb.harness.base.pcbnew.route import CopperLayer

from .preview import prepare_svg, routing_picture_layers, three_d_picture


class Rail(Net):
    GROUND = "GND"
    SUPPLY = "+3V3"
    LED = "LED_5V"


class RoutingPictureTest(unittest.TestCase):
    def test_inner_layers_with_a_plane_are_left_out(self) -> None:
        layout = BoardLayout(
            copper_layers=8,
            planes=(
                Plane(Rail.GROUND, CopperLayer.INNER_1),
                Plane(Rail.SUPPLY, CopperLayer.INNER_3),
                Plane(Rail.LED, CopperLayer.INNER_6),
            ),
        )
        self.assertEqual(
            routing_picture_layers(layout),
            "F.Cu,B.Cu,In2.Cu,In4.Cu,In5.Cu,F.SilkS,Edge.Cuts",
        )

    def test_a_layer_the_board_does_not_have_is_never_drawn(self) -> None:
        """A six-layer board has no In5, so the picture cannot ask for it."""
        planes = tuple(
            Plane(Rail.GROUND, layer)
            for layer in (
                CopperLayer.INNER_1,
                CopperLayer.INNER_2,
                CopperLayer.INNER_3,
                CopperLayer.INNER_4,
            )
        )
        self.assertEqual(
            routing_picture_layers(BoardLayout(copper_layers=6, planes=planes)),
            "F.Cu,B.Cu,F.SilkS,Edge.Cuts",
        )

    def test_a_pour_on_an_outer_layer_does_not_hide_its_tracks(self) -> None:
        layout = BoardLayout(planes=(Plane(Rail.LED, CopperLayer.TOP),))
        self.assertEqual(routing_picture_layers(layout), "F.Cu,B.Cu,F.SilkS,Edge.Cuts")


class PrepareSvgTest(unittest.TestCase):
    def test_the_picture_gets_a_substrate_behind_its_copper(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "board-top.svg"
            path.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10">'
                "<title>SVG</title><path/></svg>"
            )
            prepare_svg(path, "top")
            drawn = path.read_text()
        self.assertIn("PCB top copper", drawn)
        self.assertLess(drawn.index("<rect"), drawn.index("<path"))
        self.assertIn('width="20" height="10"', drawn)


def opacity(path: Path) -> list[bytes]:
    """The rows of the alpha channel of an 8-bit RGBA picture."""
    data, at, packed = path.read_bytes(), 8, b""
    if data[24:26] != b"\x08\x06":
        raise ValueError(f"{path.name} is not an 8-bit RGBA picture")
    width, height = (int.from_bytes(data[start : start + 4]) for start in (16, 20))
    while at < len(data):
        length, kind = int.from_bytes(data[at : at + 4]), data[at + 4 : at + 8]
        if kind == b"IDAT":
            packed += data[at + 8 : at + 8 + length]
        at += 12 + length
    raw, stride = zlib.decompress(packed), 1 + 4 * width
    rows: list[bytes] = []
    above = bytes(width)
    for start in range(0, height * stride, stride):
        row = bytearray(width)
        for x, stored in enumerate(raw[start + 4 : start + stride : 4]):
            left, up, corner = (
                (row[x - 1], above[x], above[x - 1]) if x else (0, above[0], 0)
            )
            slope = left + up - corner
            nearest = min((left, up, corner), key=lambda near: abs(slope - near))
            # The five filters of the PNG standard, by the number before each row.
            guess = (0, left, up, (left + up) // 2, nearest)[raw[start]]
            row[x] = (stored + guess) % 256
        above = bytes(row)
        rows.append(above)
    return rows


@unittest.skipUnless(shutil.which("kicad-cli"), "KiCad required")
class ThreeDPictureTest(unittest.TestCase):
    """KiCad fits a board into the picture before it turns it."""

    def picture(self, side: Side, **zoom: float) -> list[bytes]:
        """The opacity of a picture of a bare board as large as a real one."""
        with tempfile.TemporaryDirectory() as directory:
            board, picture = (
                Path(directory, "board.kicad_pcb"),
                Path(directory, "3d.png"),
            )
            Circuit(Rail, outline=BoardOutline(320, 400)).write_board(board)
            command = three_d_picture(board, picture, side, (320, 240), **zoom)
            subprocess.run(command, check=True, capture_output=True)
            return opacity(picture)

    def assert_whole(self, rows: list[bytes]) -> None:
        shown = sum(alpha > 0 for row in rows for alpha in row)
        self.assertGreater(shown, 0.2 * len(rows) * len(rows[0]))
        edges = (rows[0], rows[-1], *(row[:1] + row[-1:] for row in rows))
        self.assertFalse(any(any(edge) for edge in edges), "the board is cut off")

    def test_the_whole_board_is_in_the_picture_from_both_sides(self) -> None:
        for side in Side:
            with self.subTest(side=side):
                self.assert_whole(self.picture(side))

    def test_a_board_that_does_not_fit_is_noticed(self) -> None:
        with self.assertRaisesRegex(AssertionError, "cut off"):
            self.assert_whole(self.picture(Side.TOP, zoom=1.0))
