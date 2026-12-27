"""The files JLCPCB assembles from: which parts, and where each one goes.

JLCPCB places its own drawing of a part, not ours. In `positions.csv`:

- Mid X and Mid Y say where the origin of that drawing goes: the middle of its pads, for
  every product of this board. They count from the origin of the Gerber files, and X is
  not mirrored for an underside part.
- Rotation turns the drawing counterclockwise as seen from above the component, so an
  underside part is seen from below the board. ``LibraryTurn`` holds how far each drawing
  is turned against our land pattern.

JLCPCB's page "Pick & Place File for PCB Assembly" names the columns and the direction, but
not the side from which an underside part is seen. The rule here is that of the Fabrication
Toolkit, which JLCPCB's KiCad guide recommends, and of KiKit and KiBot. Because no maker's
page confirms it, `assembly.md` asks for a look at the placement preview before an order.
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
from ..land_pattern import LandPattern
from ..outline import BoardOutline
from ..pad import PadKind
from ..point import Point
from .bom import bought_parts, lcsc_code, lcsc_source, shopping_list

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
- `positions.csv`: where each part goes, for both sides, as JLCPCB counts it. Mid X and
  Mid Y are the middle of the pads, in millimetres from the origin of the Gerber files.
  Rotation counts counterclockwise as seen from above the component, so an underside part
  is read from below. It starts from JLCPCB's own drawing of the part, so it can differ
  from the angle in KiCad by quarter turns.
- `shopping-list.md`: everything that is not soldered to the board.

## Look at the placement preview before an order

Look at both sides. Every part must lie on its pads, with pin 1 at the printed dot and the
plus leg at the printed plus sign. Compare the marks and not only the pads: many chips,
LEDs, diodes and capacitors still fit their pads after half a turn. `docs/fabrication.md`
says how each underside part must lie.

- All parts of one kind lie turned: JLCPCB has changed its drawing, or the order names a
  substitute with another one. Read the drawing, correct `library_turn` in the part's file
  in `hardware/shared/components/`, and generate again.
- All underside parts lie turned or mirrored: JLCPCB reads them from another side than
  `positions.csv` assumes. It does not document the side, so ask JLCPCB before you change
  anything.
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
    """Check KiCad's row against the board, then say the same in JLCPCB's terms."""
    x_mm, y_mm = float(native["PosX"]), float(native["PosY"])
    underside = native["Side"] == Side.BOTTOM
    # KiCad turns a flipped footprint by 180 degrees and then counts from above the board.
    angle = float(native["Rot"])
    rotation = 180 - angle if underside else angle
    _require_declared(part, native["Side"], (x_mm, y_mm, rotation), outline)
    to_middle = _origin_to_middle(part)
    product = part.definition.product
    return (
        part.reference,
        f"{x_mm + to_middle.x_mm:.4f}",
        f"{y_mm + to_middle.y_mm:.4f}",
        "Bottom" if underside else "Top",
        f"{(rotation + _library_turn(part)) % 360:.2f}",
        product.package,
        product.part_number,
    )


def _origin_to_middle(part: BoardComponent[StrEnum]) -> Point:
    """The way from the origin of the land pattern to the middle of its pads, on the board."""
    middle = part.drawing_point(_land_pattern(part).middle)
    return Point(middle.x_mm - part.placement.x_mm, middle.y_mm - part.placement.y_mm)


def _library_turn(part: BoardComponent[StrEnum]) -> int:
    source = lcsc_source(COMPONENTS[part.definition.product.key])
    if source.library_turn is None:
        raise ValueError(
            f"{part.reference}: JLCPCB's drawing of {source.order_code} was never "
            "compared with the land pattern"
        )
    return source.library_turn.degrees


def _require_declared(
    part: BoardComponent[StrEnum],
    side: str,
    exported: tuple[float, float, float],
    outline: BoardOutline,
) -> None:
    """Compare the export with the declaration, which knows nothing of KiCad's flip."""
    placement = part.placement
    seen_from_board = (
        _land_pattern(part).board_top_view and placement.side is Side.BOTTOM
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
    solder_kinds = _land_pattern(part).solder_kinds
    if len(solder_kinds) > 1:
        return "Hybrid"
    return "SMD" if PadKind.SURFACE in solder_kinds else "Through-hole"


def _land_pattern(part: BoardComponent[StrEnum]) -> LandPattern[StrEnum]:
    pattern = part.definition.land_pattern
    if pattern is None:
        raise ValueError(f"{part.reference}: missing land pattern")
    return pattern


def _write(
    path: Path, columns: tuple[str, ...], rows: Iterable[tuple[object, ...]]
) -> None:
    # Read every row first: the placement list replaces the file it is made from.
    content = tuple(rows)
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(content)
