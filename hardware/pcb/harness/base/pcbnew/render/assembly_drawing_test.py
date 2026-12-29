"""The drawings name every part on the page of its side, and show where it belongs."""

import importlib.util
import shutil
import subprocess
import tempfile
import unittest
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import cast

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    PackageMarkings,
    Placement,
    Point,
    Side,
)
from pcb.harness.base.pcbnew.render.bom_test import (
    BARE_COPPER,
    LEADS,
    Nets,
    Pin,
    definition,
    place,
)
from shared.components import CAP_470U, RES_1K

NOTE = "A1 to H8 are squares."
DOT = Point(1.4, -1.3)
MARKED = replace(definition(RES_1K), markings=PackageMarkings(pin_one=DOT))


def _wide_board() -> Circuit[Nets]:
    """Wide enough for the heading, with two parts on each side."""
    circuit = Circuit(Nets, outline=BoardOutline(200, 60))
    for reference, part, placement in (
        ("R1", MARKED, Placement(-10, 20)),
        ("TP1", BARE_COPPER, Placement(0, -10)),
        ("R2", MARKED, Placement(10, 20, 90, Side.BOTTOM)),
        ("C1", definition(CAP_470U, LEADS), Placement(-10, 0, 90, Side.BOTTOM)),
    ):
        place(circuit, reference, part, placement)
    return circuit


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew")
    and shutil.which("kicad-cli")
    and shutil.which("pdftotext"),
    "KiCad and the Poppler tools required",
)
class AssemblyDrawingTest(unittest.TestCase):
    pages: dict[Side, str]
    sizes: dict[Side, str]
    has_ink: dict[Side, Callable[[Point], bool]]

    @classmethod
    def setUpClass(cls) -> None:
        from .assembly_drawing import write_assembly_drawings

        circuit = _wide_board()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            board = circuit.write_board(root / "sample.kicad_pcb")
            before = board.read_bytes()
            write_assembly_drawings(circuit, board, root, NOTE, _run)
            assert board.read_bytes() == before, "the drawing changed the board"
            files = {side: root / f"assembly-{side}.pdf" for side in Side}
            cls.pages = {
                side: " ".join(_output("pdftotext", "-layout", str(path), "-").split())
                for side, path in files.items()
            }
            cls.sizes = {
                side: _output("pdfinfo", str(path)) for side, path in files.items()
            }
            cls.has_ink = {side: _ink(path) for side, path in files.items()}

    def test_each_part_is_named_on_its_own_side(self) -> None:
        references = {part.reference for part in _wide_board().components()}
        for side, names in ((Side.TOP, {"R1", "TP1"}), (Side.BOTTOM, {"R2", "C1"})):
            with self.subTest(side):
                self.assertEqual(references & set(self.pages[side].split()), names)

    def test_heading_says_which_side_it_is_and_explains_the_print(self) -> None:
        for side, words in (
            (Side.TOP, "upper side, seen from above"),
            (Side.BOTTOM, "underside, seen from below"),
        ):
            with self.subTest(side):
                self.assertIn(words, self.pages[side])
                self.assertIn(NOTE, self.pages[side])

    def test_heading_says_that_bare_copper_gets_no_part(self) -> None:
        """TP1 has a frame and a name like a part, and nobody buys it."""
        for side, page in self.pages.items():
            with self.subTest(side):
                self.assertIn("not in assembly-bom.csv is bare copper", page)

    def test_page_shows_the_outline_the_frames_and_the_dot_at_pin_1(self) -> None:
        components = cast(list[BoardComponent[Pin]], _wide_board().components())
        parts = {part.reference: part for part in components}
        for side, reference in ((Side.TOP, "R1"), (Side.BOTTOM, "R2")):
            part = parts[reference]
            for what, at, wanted in (
                ("left edge of the board", Point(-100, 0), True),
                ("right edge of the board", Point(100, 0), True),
                ("frame", part.drawing_point(Point(2.5, 0)), True),
                ("dot at pin 1", part.drawing_point(DOT), True),
                ("empty place", Point(50, -20), False),
            ):
                # The middle of the board lies at (110, 60) mm on the paper.
                across = -at.x_mm if side is Side.BOTTOM else at.x_mm
                on_paper = Point(110 + across, 60 - at.y_mm)
                with self.subTest(side=side, what=what):
                    self.assertEqual(self.has_ink[side](on_paper), wanted)

    def test_each_file_is_one_page_of_the_boards_own_size(self) -> None:
        """The board has 200 x 60 mm, the paper 220 x 100 mm. A point is 25.4 / 72 mm."""
        for side, facts in self.sizes.items():
            with self.subTest(side):
                self.assertRegex(facts, r"Pages: +1\n")
                self.assertRegex(facts, r"Page size: +623\.\d+ x 283\.\d+ pts")


def _run(directory: Path, *arguments: str) -> None:
    subprocess.run(
        arguments, cwd=directory, check=True, capture_output=True, timeout=60
    )


def _ink(page: Path) -> Callable[[Point], bool]:
    """Tell whether anything black lies within 0.2 mm of a place on the paper."""
    picture = page.with_suffix(".pbm")
    dots_per_mm = 10
    resolution = str(25.4 * dots_per_mm)
    _run(
        page.parent,
        *("pdftoppm", "-mono", "-singlefile", "-r", resolution),
        *(str(page), str(picture.with_suffix(""))),
    )
    # A PBM file has a line with its kind, one with its size, and a bit for every dot.
    _, size, dots = picture.read_bytes().split(b"\n", 2)
    width = int(size.split()[0])
    bytes_per_row = (width + 7) // 8

    def is_black(column: int, row: int) -> bool:
        return bool(dots[row * bytes_per_row + column // 8] & 128 >> column % 8)

    def has_ink(place: Point) -> bool:
        column, row = round(place.x_mm * dots_per_mm), round(place.y_mm * dots_per_mm)
        return any(
            is_black(column + right, row + down)
            for right in range(-2, 3)
            for down in range(-2, 3)
        )

    return has_ink


def _output(*arguments: str) -> str:
    result = subprocess.run(
        arguments, check=True, capture_output=True, text=True, timeout=60
    )
    return result.stdout


if __name__ == "__main__":
    unittest.main()
