"""Everything that the board maker and the assembler receive, read back from disk."""

import csv
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

from pcb.harness.base.geometry import Side

from .excellon import Hole, read_drill
from .gerber import GerberFile, read_gerber
from .shapes import Place


@dataclass(frozen=True)
class PlacedPart:
    """What the assembler does: take the part with this code, turn it, put it there.

    The rotation is counterclockwise as seen from the side of the board that ``side`` names.
    """

    reference: str
    code: str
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
    parts: tuple[PlacedPart, ...]


def read_order_files(directory: Path, name: str, copper_layers: int) -> OrderFiles:
    """Read the archive for the board maker and the two lists for the assembler."""
    inner = (f"In{number}" for number in range(1, copper_layers - 1))
    purposes = ("Top", *("Inr" for _ in range(copper_layers - 2)), "Bot")
    with ZipFile(directory / f"{name}-fabrication.zip") as archive:

        def gerber(layer: str, function: str) -> GerberFile:
            member = f"{name}-{layer}.gbr"
            content = archive.read(member).decode()
            if function.startswith("Legend"):
                content = _without_clearing(content)
            file = read_gerber(member, content)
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
            parts=_read_parts(directory),
        )


def _without_clearing(content: str) -> str:
    """Leave out the end of a print file, where KiCad takes the ink away from the pads.

    No mark can lie there, because KiCad's rule check finds print on a pad.
    """
    return re.sub(r"%LPC\*%.*", "M02*", content, flags=re.DOTALL)


def _read_parts(directory: Path) -> tuple[PlacedPart, ...]:
    codes = {
        reference: row["JLCPCB Part #"]
        for row in _rows(directory / "assembly-bom.csv")
        for reference in row["Designator"].split(", ")
    }
    return tuple(
        PlacedPart(
            row["Designator"],
            codes[row["Designator"]],
            (float(row["Mid X"]), float(row["Mid Y"])),
            Side(row["Layer"].lower()),
            float(row["Rotation"]),
        )
        for row in _rows(directory / "positions.csv")
    )


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="") as file:
        return list(csv.DictReader(file))
