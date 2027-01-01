"""Whether the files for the order are complete and describe one and the same board.

The board maker, the assembler and the owner each get a different file. An order goes
wrong when these disagree, so every fact that two of them carry is compared. What the
people who buy and solder read about a part is compared with its component file, whose words
are put together here a second time. `pcb.harness.checks.fabrication` compares the archive
and the places of the parts with the circuit.
"""

import re
from collections import Counter
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast
from zipfile import ZipFile

from pcb.harness.base.pcbnew.render.bom import NEEDS_NO_QUESTION, loose_part_rows
from pcb.harness.base.pcbnew.render.fabrication import (
    DO_NOT_ORDER,
    NOT_DECLARED,
    ORDER_NOTE,
    fabrication_files,
)
from shared.components import (
    CAP_470U,
    COMPONENTS,
    DISPLAY_CONNECTOR,
    PI_SOCKET,
    ROCKER_HEADER,
    SK9822,
    USB_C_RECEPTACLE,
    ComponentSpec,
)

from .reading import read_object, read_rows

# The parts with legs in holes. The USB-C socket has surface contacts as well.
_TYPES = {
    CAP_470U.key: "THT",
    DISPLAY_CONNECTOR.key: "THT",
    PI_SOCKET.key: "THT",
    ROCKER_HEADER.key: "THT",
    USB_C_RECEPTACLE.key: "Hybrid",
}
# What its component file does not say, and the people who solder a part must read.
_HANDLING = {
    # Opsco SK9822-001 Rev B/1, page 3, "MSL: 5a", which JEDEC J-STD-033 allows a day in the open.
    SK9822.key: "Moisture level 5a: solder within 24 hours",
    USB_C_RECEPTACLE.key: "legs in holes: solder both",
}
_NOTES = "Your Instructions / Notes"
_GERBER_POINT = re.compile(r"X(-?\d+)Y(-?\d+)")
_GERBER_UNITS_PER_MM = 1_000_000  # Format 4.6, which the header must name.
_UNDERSIDE = re.compile(r"On the underside[^.]*\.")


@dataclass(frozen=True)
class _Extent:
    """The rectangle around the board outline, in the coordinates of the Gerber files."""

    left: float
    lower: float
    right: float
    upper: float

    def holds(self, x_mm: float, y_mm: float) -> bool:
        return self.left < x_mm < self.right and self.lower < y_mm < self.upper


def placed_products(generated: Path) -> dict[str, str]:
    """The approved product of every bought part on the board, by reference."""
    rows = read_rows(generated / "bom.csv")
    products = {row["Reference"]: row["Product"] for row in rows}
    if len(products) != len(rows) or not products:
        raise ValueError("bom.csv is empty or names a part twice")
    return products


def order_file_findings(generated: Path, name: str) -> Iterator[str]:
    """Compare every file that leaves the house with the others."""
    products = placed_products(generated)
    fabrication = generated / "fabrication"
    extent = _outline_extent(fabrication / f"{name}-Edge_Cuts.gbr")
    layers = cast(int, read_object(generated / "manifest.json")["copper_layers"])
    positions = read_rows(generated / "positions.csv")
    underside = {row["Designator"] for row in positions if row["Layer"] == "Bottom"}
    yield from _bom_findings(
        products, read_rows(generated / "assembly-bom.csv"), underside
    )
    yield from _position_findings(products, positions, extent)
    yield from _archive_findings(
        generated / f"{name}-fabrication.zip",
        fabrication,
        fabrication_files(name, layers),
    )
    yield from _note_findings((fabrication / ORDER_NOTE).read_text())
    loose_parts = read_rows(generated / "loose-parts.csv")
    if [tuple(row.values()) for row in loose_parts] != [
        tuple(map(str, row)) for row in loose_part_rows()
    ]:
        yield "loose-parts.csv: differs from the kit in hardware/shared/kit.py"
    for row in loose_parts:
        if spec := COMPONENTS.get(row["*Designator"]):
            yield from _row_findings(f"loose-parts.csv: {spec.key}", row, spec, "Loose")


def _coverage_findings(
    file: str, designators: Iterable[str], products: dict[str, str]
) -> Iterator[str]:
    """Each part exactly once, spelled as on the board.

    A machine may match the names letter by letter or turn them into capitals first. So
    they must agree in every letter, and differ from each other in more than their case.
    """
    listed = tuple(designators)
    for designator, count in sorted(Counter(map(str.upper, listed)).items()):
        if count > 1:
            yield f"{file}: {designator} is listed twice"
    for designator in sorted(products.keys() - set(listed)):
        yield f"{file}: {designator} is missing"
    for designator in sorted(set(listed) - products.keys()):
        yield f"{file}: {designator} is not a bought part of the board"


def _bom_findings(
    products: dict[str, str], rows: list[dict[str, str]], underside: set[str]
) -> Iterator[str]:
    file = "assembly-bom.csv"
    lines = [(row, row["*Designator"].split(", ")) for row in rows]
    yield from _coverage_findings(
        file, (name for _, designators in lines for name in designators), products
    )
    for row, designators in lines:
        number, quantity = row["*Mfg Part #"], row["*Qty"]
        if quantity != str(len(designators)):
            yield f"{file}: {number} counts {quantity}, lists {len(designators)}"
        for designator in designators:
            if product := products.get(designator):
                kind = _TYPES.get(product, "SMD")
                yield from _row_findings(
                    f"{file}: {designator}", row, COMPONENTS[product], kind
                )
        said = " ".join(_UNDERSIDE.findall(row[_NOTES]))
        wanted = _underside_words(designators, underside)
        if said != wanted:
            yield f"{file}: the notes of {number} say {said!r}, not {wanted!r}"


def _underside_words(designators: list[str], underside: set[str]) -> str:
    """What the notes must say about the parts that go below the board."""
    below = [name for name in designators if name in underside]
    if not below:
        return ""
    if below == designators:
        return "On the underside."
    return f"On the underside: {', '.join(below)}."


def _row_findings(
    place: str, row: dict[str, str], spec: ComponentSpec, kind: str
) -> Iterator[str]:
    """Compare one row of a purchase list with the component file."""
    wanted = {
        "Manufacturer": spec.manufacturer,
        "*Mfg Part #": spec.mpn,
        "Description / Value": spec.description,
        "*Package/Footprint": spec.package,
        "Type": kind,
    }
    yield from _differences(place, row, wanted)
    for words in _wanted_notes(spec):
        if words not in row[_NOTES]:
            yield f"{place}: the notes do not say {words!r}"


def _wanted_notes(spec: ComponentSpec) -> Iterator[str]:
    """Where to buy a part, what may or must not replace it, and how to handle it."""
    for source in spec.sourcing.sources:
        yield f"{source.distributor} {source.order_code}"
    texts = spec.sourcing.substitutes
    allowed = [text for text in texts if not text.startswith("never ")]
    free = [
        text for text in allowed if text.startswith(NEEDS_NO_QUESTION.get(spec.key, ()))
    ]
    if free:
        yield "Needs no question: "
    if free != allowed:
        yield "Substitutes, ask us first: "
    for text in texts:
        words = text.partition(":")[0]  # Reasons follow, which no buyer needs.
        yield re.sub("^never ", "Never ", words)
    if words := _HANDLING.get(spec.key):
        yield words


def _differences(
    place: str, row: dict[str, str], wanted: Mapping[str, str]
) -> Iterator[str]:
    for column, words in wanted.items():
        if row[column] != words:
            yield f"{place} has {column} {row[column]!r}, not {words!r}"


def _position_findings(
    products: dict[str, str], rows: list[dict[str, str]], extent: _Extent
) -> Iterator[str]:
    file = "positions.csv"
    yield from _coverage_findings(file, (row["Designator"] for row in rows), products)
    for row in rows:
        if product := products.get(row["Designator"]):
            spec = COMPONENTS[product]
            yield from _differences(
                f"{file}: {row['Designator']}",
                row,
                {"Comment": spec.mpn, "Package": spec.package},
            )
        x_mm, y_mm, rotation = (
            float(row[column]) for column in ("Mid X", "Mid Y", "Rotation")
        )
        if row["Layer"] not in ("Top", "Bottom") or not 0 <= rotation < 360:
            yield f"{file}: {row['Designator']} has no valid side or rotation"
        if not extent.holds(x_mm, y_mm):
            yield f"{file}: {row['Designator']} lies outside the board outline"


def _outline_extent(path: Path) -> _Extent:
    content = path.read_text()
    if "%FSLAX46Y46*%" not in content or "%MOMM*%" not in content:
        raise ValueError(f"{path.name} is not in millimetres with six decimals")
    points = cast(list[tuple[str, str]], _GERBER_POINT.findall(content))
    if not points:
        raise ValueError(f"{path.name} draws no outline")
    across = [int(x) / _GERBER_UNITS_PER_MM for x, _ in points]
    along = [int(y) / _GERBER_UNITS_PER_MM for _, y in points]
    return _Extent(min(across), min(along), max(across), max(along))


def _archive_findings(
    archive: Path, folder: Path, expected: tuple[str, ...]
) -> Iterator[str]:
    with ZipFile(archive) as content:
        names = content.namelist()
        for name, count in sorted(Counter(names).items()):
            if count > 1:
                yield f"{archive.name}: {name} is in it twice"
        for name in sorted(set(expected) - set(names)):
            yield f"{archive.name}: {name} is missing"
        for name in sorted(set(names) - set(expected)):
            yield f"{archive.name}: {name} does not belong in it"
        for name in sorted(set(names) & set(expected)):
            if content.read(name) != (folder / name).read_bytes():
                yield f"{archive.name}: {name} differs from the reviewed file"


def _note_findings(note: str) -> Iterator[str]:
    """Whether anything still forbids the order."""
    for line in note.splitlines():
        if NOT_DECLARED in line or line == DO_NOT_ORDER:
            yield f"{ORDER_NOTE}: says '{line}'"
