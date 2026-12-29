"""Everything that the board maker and the assembler receive, read back from disk."""

import csv
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from zipfile import ZipFile

from pcb.harness.base.geometry import Side
from pcb.harness.base.pcbnew.render.fabrication import ORDER_NOTE

from .excellon import Hole, read_drill
from .gerber import GerberFile, read_gerber
from .shapes import Place


@dataclass(frozen=True)
class PlacedPart:
    """What the assembler does: take the part with this number, turn it, put it there.

    The rotation is counterclockwise as seen from above the board, on both sides.
    """

    reference: str
    part_number: str
    middle: Place
    side: Side
    rotation_degrees: float


@dataclass(frozen=True, eq=False)
class OrderFiles:
    """The copper files go from top to bottom."""

    copper: tuple[GerberFile, ...]
    mask: Mapping[Side, GerberFile]
    paste: Mapping[Side, GerberFile]
    legend: Mapping[Side, GerberFile]
    edge: GerberFile
    holes: tuple[Hole, ...]
    note: str
    parts: tuple[PlacedPart, ...]


def read_order_files(directory: Path, name: str, copper_layers: int) -> OrderFiles:
    """Read the archive for the board maker and the two lists for the assembler."""
    inner = (f"In{number}" for number in range(1, copper_layers - 1))
    purposes = ("Top", *("Inr" for _ in range(copper_layers - 2)), "Bot")
    with ZipFile(directory / f"{name}-fabrication.zip") as archive:

        def gerber(layer: str, function: str) -> GerberFile:
            member = f"{name}-{layer}.gbr"
            content = archive.read(member).decode()
            read = _read_print if function.startswith("Legend") else read_gerber
            file = read(member, content)
            if file.function != function:
                raise ValueError(f"{member}: is {file.function}, not {function}")
            return file

        def drill(plating: str) -> tuple[Hole, ...]:
            member = f"{name}-{plating}.drl"
            holes = read_drill(member, archive.read(member).decode(), copper_layers)
            if any(hole.plated != (plating == "PTH") for hole in holes):
                raise ValueError(f"{member}: holds holes of the other kind")
            return holes

        return OrderFiles(
            copper=tuple(
                gerber(f"{layer}_Cu", f"Copper,L{number},{purpose}")
                for number, (layer, purpose) in enumerate(
                    zip(("F", *inner, "B"), purposes, strict=True), start=1
                )
            ),
            mask={
                Side.TOP: gerber("F_Mask", "Soldermask,Top"),
                Side.BOTTOM: gerber("B_Mask", "Soldermask,Bot"),
            },
            paste={
                Side.TOP: gerber("F_Paste", "Paste,Top"),
                Side.BOTTOM: gerber("B_Paste", "Paste,Bot"),
            },
            legend={
                Side.TOP: gerber("F_Silkscreen", "Legend,Top"),
                Side.BOTTOM: gerber("B_Silkscreen", "Legend,Bot"),
            },
            edge=gerber("Edge_Cuts", "Profile,NP"),
            holes=drill("PTH") + drill("NPTH"),
            note=archive.read(ORDER_NOTE).decode(),
            parts=_read_parts(directory),
        )


def _read_print(name: str, content: str) -> GerberFile:
    """At its end a print file takes the ink away from the pads. Keep the two apart."""
    ink = read_gerber(name, re.sub(r"%LPC\*%.*", "M02*", content, flags=re.DOTALL))
    everything = read_gerber(name, content.replace("%LPC*%", ""))
    return replace(ink, cleared=everything.items[len(ink.items) :])


def _read_parts(directory: Path) -> tuple[PlacedPart, ...]:
    """Both lists name the product of every part, so they must agree on it."""
    ordered = {
        reference: row["*Mfg Part #"]
        for row in _rows(directory / "assembly-bom.csv")
        for reference in row["*Designator"].split(", ")
    }
    placed: list[PlacedPart] = []
    for row in _rows(directory / "positions.csv"):
        reference, part_number = row["Designator"], row["Comment"]
        if ordered.get(reference) != part_number:
            raise ValueError(
                f"{reference}: positions.csv places {part_number}, but assembly-bom.csv "
                f"orders {ordered.get(reference, 'nothing')}"
            )
        placed.append(
            PlacedPart(
                reference,
                part_number,
                (float(row["Mid X"]), float(row["Mid Y"])),
                Side(row["Layer"].lower()),
                float(row["Rotation"]),
            )
        )
    return tuple(placed)


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as file:
        return list(csv.DictReader(file))
