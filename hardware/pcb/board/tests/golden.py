"""The circuit as three plain texts, to read in a review and to compare with.

- `netlist.txt`: one line for each part, with what every pin joins.
- `parts.txt`: one line for each product, with how many the board takes and where.
- `placement.txt`: one line for each part, X and Y in millimetres from the middle of the
  playing area, then its rotation and its side.

After a change on purpose, write them again and commit them with that change:

    just --justfile hardware/pcb/justfile record-board
"""

import sys
from collections.abc import Iterator
from enum import StrEnum
from pathlib import Path
from string import digits

from pcb.board.board import Board
from pcb.board.tests.reading import nets_of, placed_parts
from pcb.harness import BoardComponent, Circuit, Net
from shared.dimensions import PCB_CENTER_OFFSET_Y_MM

RECORDS = Path(__file__).with_name("golden_board")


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


def record[AnyNet: Net](circuit: Circuit[AnyNet], directory: Path = RECORDS) -> None:
    directory.mkdir(exist_ok=True)
    for name, text in texts(circuit).items():
        (directory / name).write_text(text)


if __name__ == "__main__":
    record(Board())
    sys.stdout.write(f"Recorded the board in {RECORDS}. Read the difference.\n")
