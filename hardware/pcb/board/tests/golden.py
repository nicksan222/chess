"""The board as four plain texts, to read in a review and to compare with.

- `netlist.txt`: one line for each part, with what every pin joins.
- `parts.txt`: one line for each product, with how many the board takes and where.
- `placement.txt`: one line for each part, X and Y in millimetres from the middle of the
  playing area, then its rotation and its side.
- `drills.txt`: how many holes of each size the routed board has. A slot has two sizes.

After a change on purpose, write them again and commit them with that change:

    just --justfile hardware/pcb/justfile record-board
"""

import sys
from collections import Counter
from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path
from string import digits
from tempfile import TemporaryDirectory

from pcb.board.board import Board
from pcb.board.tests.reading import nets_of, placed_parts
from pcb.harness import BoardComponent, Circuit, Net
from shared.dimensions import PCB_CENTER_OFFSET_Y_MM

RECORDS = Path(__file__).with_name("golden_board")
DRILLS = "drills.txt"


def _counted(reference: str) -> tuple[str, int]:
    """Sort C2 before C10."""
    letters = reference.rstrip(digits)
    return letters, int(reference.removeprefix(letters))


def _parts_in_order[AnyNet: Net](
    circuit: Circuit[AnyNet],
) -> list[BoardComponent[StrEnum]]:
    return sorted(placed_parts(circuit), key=lambda part: _counted(part.reference))


def netlist[AnyNet: Net](circuit: Circuit[AnyNet]) -> Iterator[str]:
    for part in _parts_in_order(circuit):
        pins = nets_of(circuit, part.reference).items()
        joined = " ".join(f"{pin}={net}" for pin, net in pins)
        yield f"{part.reference} {part.definition.product.key}: {joined}"


def parts[AnyNet: Net](circuit: Circuit[AnyNet]) -> Iterator[str]:
    references: dict[tuple[str, str], list[str]] = {}
    for part in _parts_in_order(circuit):
        product = part.definition.product
        line = product.key, product.part_number
        references.setdefault(line, []).append(part.reference)
    for (key, part_number), placed in sorted(references.items()):
        yield f"{len(placed)} x {key} {part_number}: {' '.join(placed)}"


def placement[AnyNet: Net](circuit: Circuit[AnyNet]) -> Iterator[str]:
    for part in _parts_in_order(circuit):
        place = part.placement
        # Adding zero turns -0.0 into 0.0, which is the same place on the board.
        x_mm = round(place.x_mm, 3) + 0.0
        y_mm = round(place.y_mm + PCB_CENTER_OFFSET_Y_MM, 3) + 0.0
        yield (
            f"{part.reference} {x_mm:.3f} {y_mm:.3f} "
            f"{place.rotation_degrees:g} {place.side}"
        )


def texts[AnyNet: Net](circuit: Circuit[AnyNet]) -> dict[str, str]:
    """The records of a circuit, by file name."""
    return {
        name: "\n".join((*lines, ""))
        for name, lines in (
            ("netlist.txt", netlist(circuit)),
            ("parts.txt", parts(circuit)),
            ("placement.txt", placement(circuit)),
        )
    }


def write_routed[AnyNet: Net](circuit: Circuit[AnyNet], directory: Path) -> Path:
    """Write a routed circuit as a KiCad project; return the board with filled planes."""
    from pcb.harness.base.pcbnew.render.fill import fill_planes
    from pcb.harness.base.pcbnew.render.project import write_project

    write_project(circuit, directory, "board")
    path = directory / "board.kicad_pcb"
    fill_planes(path)
    return path


def drills(board_path: Path) -> str:
    """The holes of a KiCad board, plated ones first, then by size."""
    import pcbnew

    board = pcbnew.LoadBoard(str(board_path))
    holes: Counter[tuple[str, float, float]] = Counter()
    for track in board.GetTracks():
        if isinstance(track, pcbnew.PCB_VIA):
            size = pcbnew.ToMM(track.GetDrillValue())
            holes["plated", size, size] += 1
    for pad in (pad for part in board.GetFootprints() for pad in part.Pads()):
        size = pad.GetDrillSize()
        if size.x:
            bare = pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
            kind = "unplated" if bare else "plated"
            holes[kind, pcbnew.ToMM(size.x), pcbnew.ToMM(size.y)] += 1
    return "".join(
        f"{count} x {kind} {width:g}{'' if width == height else f' x {height:g}'} mm\n"
        for (kind, width, height), count in sorted(holes.items())
    )


def record[AnyNet: Net](circuit: Circuit[AnyNet], directory: Path = RECORDS) -> None:
    directory.mkdir(exist_ok=True)
    for name, text in texts(circuit).items():
        (directory / name).write_text(text)


if __name__ == "__main__":
    approved = Board()
    record(approved)
    approved.route()
    with TemporaryDirectory() as scratch:
        routed = write_routed(approved, Path(scratch) / "board")
        (RECORDS / DRILLS).write_text(drills(routed))
    sys.stdout.write(f"Recorded the board in {RECORDS}. Read the difference.\n")
