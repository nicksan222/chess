"""The files JLCPCB assembles from: which parts, and where each one goes.

Its pages name the columns and say that rotation counts counterclockwise in degrees. They
do not say from which side an underside part is seen. The tools its users rely on (KiKit,
Fabrication Toolkit) give the angle as seen from above the component, so this file does
too, and `assembly.md` asks for a look at the maker's preview before an order.
"""

import csv
import math
import re
from collections.abc import Iterable, Mapping
from enum import StrEnum
from pathlib import Path

from shared.components import COMPONENTS

from ...circuit import Circuit
from ...component import BoardComponent
from ...geometry import Side
from ...net import Net
from ..outline import BoardOutline
from ..pad import PadKind
from .bom import bought_parts, lcsc_code, shopping_list

BOM_COLUMNS = (
    "Comment",
    "Designator",
    "Footprint",
    "JLCPCB Part #",
    "Quantity",
    "Manufacturer",
    "Manufacturer Part Number",
    "Type",
)
PLACEMENT_COLUMNS = (
    "Designator",
    "Mid X",
    "Mid Y",
    "Layer",
    "Rotation",
    "Package",
    "Manufacturer Part Number",
)
# In millimetres and degrees: finer than any machine places a part.
_TOLERANCE = 0.01

_GUIDE = """\
# Assembly files

- `assembly-bom.csv`: the parts on the board, one row per product with its LCSC code.
- `positions.csv`: where each part goes, for both sides. Millimetres from the origin of
  the Gerber files. Rotation counts counterclockwise as seen from above the component, so
  an underside part is read from below.
- `shopping-list.md`: everything that is not soldered to the board.

JLCPCB does not document from which side it reads the rotation of an underside part, and
the zero position of a part in its library can differ from the maker's drawing. Before an
order, look at every part with a pin 1 or a polarity in the maker's placement preview, on
both sides, and compare it with the marks on the silkscreen.
"""


def write_assembly[BoardNet: Net](circuit: Circuit[BoardNet], directory: Path) -> None:
    """Turn KiCad's position list into JLCPCB's, and write the purchase lists beside it."""
    outline = circuit.outline
    if outline is None:
        raise ValueError("assembly files need a board outline")
    parts = bought_parts(circuit)
    path = directory / "positions.csv"
    native = _native_rows(path)
    placed = {part.reference for part in parts}
    known = {part.reference for part in circuit.components()}
    if not placed <= native.keys() <= known:
        raise ValueError("native placement coverage must match the board exactly")
    _write(
        path,
        PLACEMENT_COLUMNS,
        (_placement_row(part, native[part.reference], outline) for part in parts),
    )
    _write(directory / "assembly-bom.csv", BOM_COLUMNS, _bom_rows(parts))
    (directory / "shopping-list.md").write_text(shopping_list())
    (directory / "assembly.md").write_text(_GUIDE)


def _native_rows(path: Path) -> dict[str, dict[str, str]]:
    with path.open(newline="") as file:
        rows = list(csv.DictReader(file))
    by_reference = {row["Ref"]: row for row in rows}
    if len(by_reference) != len(rows):
        raise ValueError("native placement coverage repeats a part")
    return by_reference


def _placement_row(
    part: BoardComponent[StrEnum], native: Mapping[str, str], outline: BoardOutline
) -> tuple[object, ...]:
    x_mm, y_mm = float(native["PosX"]), float(native["PosY"])
    underside = native["Side"] == Side.BOTTOM
    # KiCad turns a flipped footprint by 180 degrees and then counts from above the board.
    angle = float(native["Rot"])
    rotation = 180 - angle if underside else angle
    _require_declared(part, native["Side"], (x_mm, y_mm, rotation), outline)
    product = part.definition.product
    return (
        part.reference,
        f"{x_mm:.4f}",
        f"{y_mm:.4f}",
        "Bottom" if underside else "Top",
        f"{rotation % 360:.2f}",
        product.package,
        product.part_number,
    )


def _require_declared(
    part: BoardComponent[StrEnum],
    side: str,
    exported: tuple[float, float, float],
    outline: BoardOutline,
) -> None:
    """Compare the export with the declaration, which knows nothing of KiCad's flip."""
    placement = part.placement
    pattern = part.definition.land_pattern
    seen_from_board = (
        pattern is not None and pattern.board_top_view and placement.side is Side.BOTTOM
    )
    x_mm, y_mm, rotation = exported
    turned = rotation - placement.rotation_degrees * (-1 if seen_from_board else 1)
    offsets = (
        x_mm - (placement.x_mm + outline.width_mm / 2),
        y_mm - (placement.y_mm - outline.height_mm / 2),
        math.remainder(turned, 360) if math.isfinite(turned) else math.nan,
    )
    # A comparison with NaN is false, so an unreadable number is refused as well.
    if side != placement.side or not all(abs(value) < _TOLERANCE for value in offsets):
        raise ValueError(
            f"{part.reference}: the exported position does not match the board"
        )


def _bom_rows(
    parts: Iterable[BoardComponent[StrEnum]],
) -> Iterable[tuple[object, ...]]:
    grouped: dict[str, list[BoardComponent[StrEnum]]] = {}
    for part in parts:
        grouped.setdefault(part.definition.product.key, []).append(part)
    for key, group in sorted(grouped.items()):
        spec = COMPONENTS[key]
        yield (
            spec.description,
            ", ".join(sorted((part.reference for part in group), key=_reading_order)),
            spec.package,
            lcsc_code(spec),
            len(group),
            spec.manufacturer,
            spec.mpn,
            _mounting(group[0]),
        )


def _reading_order(reference: str) -> tuple[str, int]:
    """R2 before R10."""
    digits = re.search(r"\d+", reference)
    return reference.rstrip("0123456789"), int(digits[0]) if digits else 0


def _mounting(part: BoardComponent[StrEnum]) -> str:
    pattern = part.definition.land_pattern
    if pattern is None:
        raise ValueError(f"{part.reference}: missing land pattern")
    if len(pattern.solder_kinds) > 1:
        return "Hybrid"
    return "SMD" if PadKind.SURFACE in pattern.solder_kinds else "Through-hole"


def _write(
    path: Path, columns: tuple[str, ...], rows: Iterable[tuple[object, ...]]
) -> None:
    # Read every row first: the placement list replaces the file it is made from.
    content = tuple(rows)
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(content)
