"""Drawings by which a person finds every part: `assembly-top.pdf` and `assembly-bottom.pdf`.

Each shows one side as it looks from there, so the underside is mirrored. It has the
outline, the holes and the printed marks, and a frame with its name for every part.
"""

from pathlib import Path
from tempfile import TemporaryDirectory

import pcbnew

from ...circuit import Circuit
from ...geometry import Side
from ...net import Net
from ..outline import BoardOutline
from .fabrication import ToolRunner

# Free paper round the board, and more of it above for the heading.
_MARGIN_MM = 10
_HEADING_MM = 30
_TITLE_HEIGHT_MM, _NOTE_HEIGHT_MM = 4, 2.5
# KiCad's standard paper, which is smaller than a large board.
_STANDARD_PAPER = '(paper "A4")'
_LAYERS = {
    Side.TOP: "F.CrtYd,F.Fab,F.SilkS,Edge.Cuts",
    Side.BOTTOM: "B.CrtYd,B.Fab,B.SilkS,Edge.Cuts",
}
_TITLES = {
    Side.TOP: "Assembly drawing, upper side, seen from above",
    Side.BOTTOM: "Assembly drawing, underside, seen from below",
}
_FRAMES = "A frame is the room of a part and a little larger than its body."
_BARE_COPPER = (
    "A name that is not in assembly-bom.csv is bare copper: solder nothing to it."
)


def write_assembly_drawings[BoardNet: Net](
    circuit: Circuit[BoardNet],
    board_path: Path,
    directory: Path,
    print_note: str,
    run: ToolRunner,
) -> None:
    """Draw both sides of a saved board. ``print_note`` explains its printed marks."""
    outline = circuit.outline
    if outline is None:
        raise ValueError("assembly drawings need a board outline")
    with TemporaryDirectory() as folder:
        sheet = Path(folder) / "assembly.kicad_pcb"
        _write_sheet(board_path, sheet, outline, print_note)
        for side in Side:
            run(
                directory,
                *("kicad-cli", "pcb", "export", "pdf", "--mode-single"),
                *("--black-and-white", "--layers", _LAYERS[side]),
                *(("--mirror",) if side is Side.BOTTOM else ()),
                *("-o", str(directory / f"assembly-{side}.pdf")),
                str(sheet),
            )


def _write_sheet(
    board_path: Path, sheet: Path, outline: BoardOutline, print_note: str
) -> None:
    """Copy the board to paper of its size, with a heading above each side.

    Tracks and planes stay where they were, because no copper is drawn.
    """
    board = pcbnew.LoadBoard(str(board_path))
    down = pcbnew.VECTOR2I(pcbnew.FromMM(_MARGIN_MM), pcbnew.FromMM(_HEADING_MM))
    for item in (*board.GetFootprints(), *board.GetDrawings()):
        item.Move(down)
    width_mm = outline.width_mm + 2 * _MARGIN_MM
    height_mm = outline.height_mm + _HEADING_MM + _MARGIN_MM
    for side in Side:
        for text, y_mm, letter_mm in (
            (_TITLES[side], 8, _TITLE_HEIGHT_MM),
            (_FRAMES, 14, _NOTE_HEIGHT_MM),
            (_BARE_COPPER, 19, _NOTE_HEIGHT_MM),
            (print_note, 24, _NOTE_HEIGHT_MM),
        ):
            if text:
                _write_line(board, side, text, (width_mm / 2, y_mm), letter_mm)
    pcbnew.SaveBoard(str(sheet), board, aSkipSettings=True)
    content = sheet.read_text()
    if content.count(_STANDARD_PAPER) != 1:
        raise ValueError(f"{board_path.name}: unexpected paper size")
    paper = f'(paper "User" {width_mm:g} {height_mm:g})'
    sheet.write_text(content.replace(_STANDARD_PAPER, paper))


def _write_line(
    board: pcbnew.BOARD,
    side: Side,
    words: str,
    centre_mm: tuple[float, float],
    height_mm: float,
) -> None:
    text = pcbnew.PCB_TEXT(board)
    text.SetText(words)
    text.SetLayer(pcbnew.B_Fab if side is Side.BOTTOM else pcbnew.F_Fab)
    text.SetMirrored(side is Side.BOTTOM)
    text.SetPosition(pcbnew.VECTOR2I(*map(pcbnew.FromMM, centre_mm)))
    size = pcbnew.FromMM(height_mm)
    text.SetTextSize(pcbnew.VECTOR2I(size, size))
    text.SetTextThickness(size // 8)
    board.Add(text)
