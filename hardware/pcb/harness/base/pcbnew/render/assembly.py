"""The files PCBWay assembles from: which parts, and where each one goes.

`assembly-bom.csv` has the columns of PCBWay's sample list. `positions.csv` is KiCad's own
position file, which PCBWay's guide "Generate Position File in Kicad" asks for, in the
columns of PCBWay's sample. It differs from the guide in two points: it counts from the upper
left corner, like the Gerber files, and Mid is the middle of the pads, not KiCad's origin.

- Mid X and Mid Y are the middle of the pads, because the machine sets a part on its pads
  and nobody outside this project knows the origin of a land pattern. PCBWay's sample keeps
  the two apart as well: Mid is the middle of the pads there, and Ref the origin. X is not
  mirrored for an underside part.
- Rotation is the angle that KiCad writes, for both sides: counterclockwise as seen from
  above the board. On the underside, 0 is the part as drawn from above, mirrored so that its
  upper edge becomes its lower edge; left stays left. PCBWay's own plug-in for KiCad sends
  the same angle, so it is not converted for the underside.

The sample has no underside part, and no page says how PCBWay reads its angle. That is why
`assembly.md` asks for a comparison with the printed marks and for photos.
"""

import csv
import math
import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from enum import StrEnum
from itertools import islice
from pathlib import Path

from shared.components import (
    COMPONENTS,
    DISPLAY_CONNECTOR,
    EFUSE,
    SK9822,
    ComponentSpec,
)

from ...circuit import Circuit
from ...component import BoardComponent
from ...geometry import Side
from ...net import Net
from ..land_pattern import LandPattern
from ..outline import BoardOutline
from ..pad import PadKind
from ..point import Point
from .bom import (
    BOM_COLUMNS,
    bought_parts,
    buying_notes,
    loose_part_rows,
    write_table,
)
from .fabrication import STENCIL_MM

PLACEMENT_COLUMNS = (
    "Designator",
    "Package",
    "Mid X",
    "Mid Y",
    "Layer",
    "Rotation",
    "Comment",
)
# What the people at the machine must know about a part beyond its place.
HANDLING = {
    # Opsco SK9822-A, "MSL: 5a". JEDEC J-STD-033 gives this level one day in the open.
    SK9822.key: "Moisture level 5a: solder within 24 hours of opening the bag, or bake "
    "first.",
    # Their makers draw smaller openings than the pads, for a stencil of this thickness.
    DISPLAY_CONNECTOR.key: f"Stencil: {STENCIL_MM} mm thick.",
    EFUSE.key: f"Stencil: {STENCIL_MM} mm thick.",
}
# In millimetres and degrees: finer than any machine places a part.
_TOLERANCE = 0.01
# A machine that looks for the middle of the body would notice a larger distance from Mid.
_SAME_MIDDLE_MM = 0.1

_GUIDE = """\
# Assembly files

For the people at PCBWay who solder the board, and for the owner who checks their photos.

- `assembly-bom.csv`: the parts of one board, one row per product. The notes name the shops'
  codes, the substitutes and what a part needs. Ask before you fit a substitute.
- `positions.csv`: where every part goes, in millimetres and degrees, for both sides. Parts
  with legs in holes are listed too.
- `assembly-top.pdf` and `assembly-bottom.pdf`: the name and the place of every part, one
  page for each side. Enlarge them on the screen. The underside is drawn as seen from below.
{print_note}- `loose-parts.csv`: everything else to buy for one product, in the same columns.

## How the positions count

- **Mid X and Mid Y** are the middle of the pads. They count from the origin of the Gerber
  files, the upper left corner of the board, so Y is negative. X is not mirrored for the
  underside.
{bodies}- **Rotation** is the angle that KiCad writes, for both sides: counterclockwise as seen from
  above the board. On the underside, 0 is the part as drawn from above, mirrored so that its
  upper edge becomes its lower edge; left stays left.
{example}- **0 degrees** is how this project draws a part. Your library may draw it another way, so
  compare the printed marks before you solder.

## Compare the marks before you solder

A printed dot is at pin 1, on a diode at the cathode. A printed plus sign is at the plus leg
of a capacitor. Compare these marks and not only the pads: many chips, LEDs, diodes and
capacitors still fit their pads after half a turn, and then they fail or burst.

Please solder one board first and send photos of both its sides. Solder the others after the
owner has agreed. The owner compares the marks in the photos with the two drawings.
`board-3d-top.png` and `board-3d-bottom.png` show what a soldered board looks like,
`board-top.svg` and `board-bottom.svg` the copper, the print and the names.
"""


def write_assembly[BoardNet: Net](
    circuit: Circuit[BoardNet], directory: Path, print_note: str = ""
) -> None:
    """Turn KiCad's position list into PCBWay's, and write the purchase lists beside it.

    ``print_note`` explains what someone could take for the name of a part on the board.
    """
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
    write_table(
        path,
        PLACEMENT_COLUMNS,
        (_placement_row(part, native[part.reference], outline) for part in parts),
    )
    write_table(directory / "assembly-bom.csv", BOM_COLUMNS, _bom_rows(parts))
    write_table(directory / "loose-parts.csv", BOM_COLUMNS, loose_part_rows())
    (directory / "assembly.md").write_text(_guide(parts, native, outline, print_note))


def _guide(
    parts: tuple[BoardComponent[StrEnum], ...],
    native: Mapping[str, Mapping[str, str]],
    outline: BoardOutline,
    print_note: str,
) -> str:
    """The text for people, with the facts and the example of this very board."""
    bodies = (text for part in parts if (text := _body_beside_pads(part)))
    examples = (
        _underside_example(part, plus, native[part.reference], outline)
        for part in parts
        if part.placement.side is Side.BOTTOM
        and (plus := part.definition.markings.polarity)
    )
    return _GUIDE.format(
        print_note=f"  {print_note}\n" if print_note else "",
        bodies="".join(f"  {text}\n" for text in bodies),
        example="".join(f"  {text}\n" for text in islice(examples, 1)),
    )


def _body_beside_pads(part: BoardComponent[StrEnum]) -> str:
    """How far the body of a part for the machine is off the middle of its pads."""
    pattern = _land_pattern(part)
    if PadKind.SURFACE not in pattern.solder_kinds:
        return ""
    body = part.local_point(*part.definition.drawn_model.middle_mm)
    pads = part.drawing_point(pattern.middle)
    ways = [
        f"{abs(distance):.2f} mm further {forward if distance > 0 else backward}"
        for distance, forward, backward in (
            (body.x_mm - pads.x_mm, "right", "left"),
            (body.y_mm - pads.y_mm, "up", "down"),
        )
        if abs(distance) > _SAME_MIDDLE_MM
    ]
    if not ways:
        return ""
    return f"The middle of the body of {part.reference} lies {' and '.join(ways)} than Mid."


def _underside_example(
    part: BoardComponent[StrEnum],
    plus: Point,
    native: Mapping[str, str],
    outline: BoardOutline,
) -> str:
    """The angle of a capacitor underneath, and where that puts the leg at its plus sign."""
    leg = min(
        (pad.center for pad in _land_pattern(part).contacts),
        key=lambda place: math.dist((place.x_mm, place.y_mm), (plus.x_mm, plus.y_mm)),
    )
    at = part.drawing_point(leg)
    return (
        f"Example: {part.reference} has {float(native['Rot']) % 360:.2f}, and its plus leg "
        f"is at X {at.x_mm + outline.width_mm / 2:.2f}, "
        f"Y {at.y_mm - outline.height_mm / 2:.2f}."
    )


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
    """Check KiCad's row against the board, then name the middle of the pads."""
    x_mm, y_mm, angle = (float(native[column]) for column in ("PosX", "PosY", "Rot"))
    _require_declared(part, native["Side"], (x_mm, y_mm, angle), outline)
    # The way from the origin of the land pattern to the middle of its pads.
    middle = part.drawing_point(_land_pattern(part).middle)
    product = part.definition.product
    return (
        part.reference,
        product.package,
        f"{x_mm + middle.x_mm - part.placement.x_mm:.4f}",
        f"{y_mm + middle.y_mm - part.placement.y_mm:.4f}",
        "Bottom" if part.placement.side is Side.BOTTOM else "Top",
        f"{angle % 360:.2f}",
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
    x_mm, y_mm, angle = exported
    declared = placement.rotation_degrees
    if placement.side is Side.BOTTOM:
        # The board counts from below, where the turn runs the other way, unless the land
        # pattern is drawn as seen from above the board.
        seen_from_above = _land_pattern(part).board_top_view
        declared = 180 + declared if seen_from_above else 180 - declared
    offsets = (
        x_mm - (placement.x_mm + outline.width_mm / 2),
        y_mm - (placement.y_mm - outline.height_mm / 2),
        math.remainder(angle - declared, 360) if math.isfinite(angle) else math.nan,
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
    for item, (key, group) in enumerate(sorted(grouped.items()), start=1):
        spec = COMPONENTS[key]
        yield (
            item,
            _designators(group),
            len(group),
            spec.manufacturer,
            spec.mpn,
            spec.description,
            spec.package,
            _mounting(group[0]),
            " ".join(_notes(spec, group)),
        )


def _notes(
    spec: ComponentSpec, group: Sequence[BoardComponent[StrEnum]]
) -> Iterator[str]:
    """Where to buy a product, what may replace it, and how to handle it."""
    yield from buying_notes(spec)
    underside = [part for part in group if part.placement.side is Side.BOTTOM]
    if len(underside) == len(group):
        yield "On the underside."
    elif underside:
        yield f"On the underside: {_designators(underside)}."
    if len(_land_pattern(group[0]).solder_kinds) > 1:
        yield "Surface pads and legs in holes: solder both."
    if handling := HANDLING.get(spec.key):
        yield handling


def _designators(parts: Iterable[BoardComponent[StrEnum]]) -> str:
    return ", ".join(sorted((part.reference for part in parts), key=_reading_order))


def _reading_order(reference: str) -> tuple[str, int]:
    """R2 before R10."""
    digits = re.search(r"\d+", reference)
    return reference.rstrip("0123456789"), int(digits[0]) if digits else 0


def _mounting(part: BoardComponent[StrEnum]) -> str:
    """The word for the kind of joints. PCBWay calls a part with both kinds Hybrid."""
    kinds = _land_pattern(part).solder_kinds
    if len(kinds) > 1:
        return "Hybrid"
    return "SMD" if PadKind.SURFACE in kinds else "THT"


def _land_pattern(part: BoardComponent[StrEnum]) -> LandPattern[StrEnum]:
    pattern = part.definition.land_pattern
    if pattern is None:
        raise ValueError(f"{part.reference}: missing land pattern")
    return pattern
