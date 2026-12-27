"""Whether the files for the order are complete and describe one and the same board.

The board maker, the assembler and the owner each get a different file. An order goes
wrong when these disagree, so every fact that two of them carry is compared.
"""

import re
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import cast
from zipfile import ZipFile

from pcb.harness.base.pcbnew.render.bom import lcsc_code, shopping_list
from pcb.harness.base.pcbnew.render.fabrication import (
    DO_NOT_ORDER,
    NOT_DECLARED,
    ORDER_NOTE,
    fabrication_files,
)
from shared.components import COMPONENTS

from .reading import read_object, read_rows

# JLCPCB's limit for one line of a parts list.
MAX_DESIGNATORS = 200
_GERBER_POINT = re.compile(r"X(-?\d+)Y(-?\d+)")
_GERBER_UNITS_PER_MM = 1_000_000  # Format 4.6, which the header must name.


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
    yield from _bom_findings(products, read_rows(generated / "assembly-bom.csv"))
    yield from _position_findings(
        products, read_rows(generated / "positions.csv"), extent
    )
    yield from _archive_findings(
        generated / f"{name}-fabrication.zip",
        fabrication,
        fabrication_files(name, layers),
    )
    yield from _note_findings((fabrication / ORDER_NOTE).read_text(), extent, layers)
    if (generated / "shopping-list.md").read_text() != shopping_list():
        yield "shopping-list.md: differs from the kit in hardware/shared/kit.py"


def _coverage_findings(
    file: str, designators: Iterable[str], products: dict[str, str]
) -> Iterator[str]:
    """Each part exactly once, spelled as on the board.

    JLCPCB matches its two files by the exact name and later turns every name into
    capitals, so names must agree letter by letter and differ in more than their case.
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
    products: dict[str, str], rows: list[dict[str, str]]
) -> Iterator[str]:
    file = "assembly-bom.csv"
    lines = [(row, row["Designator"].split(", ")) for row in rows]
    yield from _coverage_findings(
        file, (name for _, designators in lines for name in designators), products
    )
    for row, designators in lines:
        code = row["JLCPCB Part #"]
        if row["Quantity"] != str(len(designators)):
            yield f"{file}: {code} counts {row['Quantity']}, lists {len(designators)}"
        if len(designators) > MAX_DESIGNATORS:
            yield f"{file}: {code} lists more than {MAX_DESIGNATORS} parts on one line"
        for designator in designators:
            if product := products.get(designator):
                spec = COMPONENTS[product]
                for stated, approved in (
                    (code, lcsc_code(spec)),
                    (row["Manufacturer"], spec.manufacturer),
                    (row["Manufacturer Part Number"], spec.mpn),
                ):
                    if stated != approved:
                        yield f"{file}: {designator} is a {product}, not {stated}"


def _position_findings(
    products: dict[str, str], rows: list[dict[str, str]], extent: _Extent
) -> Iterator[str]:
    file = "positions.csv"
    yield from _coverage_findings(file, (row["Designator"] for row in rows), products)
    for row in rows:
        product = products.get(row["Designator"])
        stated = row["Manufacturer Part Number"]
        if product and COMPONENTS[product].mpn != stated:
            yield f"{file}: {row['Designator']} is a {product}, not {stated}"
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


def _note_findings(note: str, extent: _Extent, layers: int) -> Iterator[str]:
    lines = note.splitlines()
    for line in lines:
        if NOT_DECLARED in line:
            yield f"{ORDER_NOTE}: {line}"
        if line == DO_NOT_ORDER:
            yield f"{ORDER_NOTE}: says '{line}'"
    size = f"{extent.right - extent.left:g} x {extent.upper - extent.lower:g}"
    if not any(line.startswith(f"Size: {size} x ") for line in lines):
        yield f"{ORDER_NOTE}: the size is not the outline's {size} mm"
    if not any(line.startswith(f"Layers: {layers}, ") for line in lines):
        yield f"{ORDER_NOTE}: the layer count is not the board's {layers}"
