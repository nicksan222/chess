"""On the drawings for the assembler, every name can be read and stands at its part.

Printed names are a board matter: `printed_names_test.py` reads them. Here all names of one
side are looked at together, because the parts without a printed name are named only here.
"""

import subprocess
from collections.abc import Iterator
from itertools import combinations
from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.generate import run
from pcb.board.markings import PRINT_NOTE
from pcb.harness import Side
from pcb.harness.base.pcbnew.render.assembly_drawing import write_assembly_drawings
from pcb.harness.base.pcbnew.render.bom import bought_parts

DRAWN_LAYERS = {
    Side.TOP: (pcbnew.F_SilkS, pcbnew.F_Fab),
    Side.BOTTOM: (pcbnew.B_SilkS, pcbnew.B_Fab),
}


@pytest.fixture
def board(routed_file: Path) -> pcbnew.BOARD:
    """A copy in memory that a test may change."""
    return pcbnew.LoadBoard(str(routed_file))


def names_and_marks(
    board: pcbnew.BOARD, side: Side
) -> Iterator[tuple[str, pcbnew.SHAPE]]:
    """Every text and every dot, sign and line of one drawing, with the part it is of."""
    layers = DRAWN_LAYERS[side]
    for part in board.GetFootprints():
        name = part.Reference()
        if name.IsVisible() and name.GetLayer() in layers:
            yield part.GetReference(), name.GetEffectiveShape()
        for mark in part.GraphicalItems():
            if mark.GetLayer() in layers:
                yield f"mark of {part.GetReference()}", mark.GetEffectiveShape()
    for item in board.GetDrawings():
        if isinstance(item, pcbnew.PCB_TEXT) and item.GetLayer() in layers:
            yield item.GetText(), item.GetEffectiveShape()


def covered_names(board: pcbnew.BOARD) -> set[str]:
    """Pairs that lie on each other. The marks of a part may cross each other."""
    return {
        f"{first} and {second}"
        for side in Side
        for (first, ink), (second, other) in combinations(
            names_and_marks(board, side), 2
        )
        if not (first.startswith("mark of") and second.startswith("mark of"))
        and ink.Collide(other, 0)
    }


def test_no_name_lies_on_another_name_or_mark(board: pcbnew.BOARD) -> None:
    assert covered_names(board) == set()


def test_names_in_kicads_own_size_would_cover_each_other(board: pcbnew.BOARD) -> None:
    size = pcbnew.FromMM(1.27)
    for part in board.GetFootprints():
        if part.Reference().GetLayer() == pcbnew.F_Fab:
            part.Reference().SetTextSize(pcbnew.VECTOR2I(size, size))
    assert covered_names(board)


def test_drawings_name_every_fitted_part(
    routed_board: Board, routed_file: Path, tmp_path: Path
) -> None:
    write_assembly_drawings(routed_board, routed_file, tmp_path, PRINT_NOTE, run)
    for side in Side:
        page = subprocess.run(
            ("pdftotext", "-layout", str(tmp_path / f"assembly-{side}.pdf"), "-"),
            check=True,
            capture_output=True,
            text=True,
            timeout=60,
        ).stdout
        fitted = {
            part.reference
            for part in bought_parts(routed_board)
            if part.placement.side is side
        }
        assert fitted
        assert fitted <= set(page.split())
        assert PRINT_NOTE in " ".join(page.split())
