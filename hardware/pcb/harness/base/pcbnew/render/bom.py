"""What to buy for one board: the parts on it, and the loose parts beside it.

Bare copper, such as a test pad, is placed like a part but nobody buys or fits it, so it
appears in no list.
"""

import csv
from enum import StrEnum
from pathlib import Path
from typing import cast

from shared.components import (
    COMPONENTS,
    PIECE_MAGNET,
    SCREEN_SHIM,
    TOUCHSCREEN,
    ComponentSpec,
)
from shared.kit import ALTERNATIVES, OFF_BOARD_QUANTITIES
from shared.sourcing import Distributor, Source

from ...circuit import Circuit
from ...component import BoardComponent
from ...net import Net

_LINE_BREAK = "<br>"  # The only one a Markdown table cell can hold.
# What a buyer has to know beyond the quantity one board takes.
NOTES = {
    TOUCHSCREEN.key: "Buy one spare.",
    SCREEN_SHIM.key: "Each post takes one of 0.5 mm, two of 0.2 mm and one of 0.1 mm. "
    "Buy extra: the glass height is set with them.",
    PIECE_MAGNET.key: "Buy a few spares.",
}


def bought_parts[BoardNet: Net](
    circuit: Circuit[BoardNet],
) -> tuple[BoardComponent[StrEnum], ...]:
    """The placed parts that the assembler buys and fits, without bare copper.

    Bare copper takes no solder paste. Any other part must be an approved product, so a
    forgotten approval stops the export instead of leaving a gap on the board.
    """
    parts = tuple(
        cast(BoardComponent[StrEnum], part)
        for part in circuit.components()
        if isinstance(part, BoardComponent)
    )
    if len(parts) != len(circuit.components()):
        raise ValueError("purchase lists need BoardComponent instances")
    for part in parts:
        if not _is_approved(part) and not _is_bare_copper(part):
            raise ValueError(
                f"{part.reference}: {part.definition.product.key} is not an approved "
                "part, and its pads take solder paste, so it is not bare copper"
            )
    return tuple(part for part in parts if _is_approved(part))


def _is_approved(part: BoardComponent[StrEnum]) -> bool:
    return part.definition.product.key in COMPONENTS


def _is_bare_copper(part: BoardComponent[StrEnum]) -> bool:
    pattern = part.definition.land_pattern
    return pattern is not None and not any(pad.paste for pad in pattern.pads)


def lcsc_source(spec: ComponentSpec) -> Source:
    """Where JLCPCB takes the part from, because it assembles from LCSC's shelves."""
    for source in spec.sourcing.sources:
        if source.distributor is Distributor.LCSC:
            return source
    raise ValueError(f"{spec.key}: a part on the board needs an LCSC code")


def lcsc_code(spec: ComponentSpec) -> str:
    """The code that names the part in both files for the assembler."""
    return lcsc_source(spec).order_code


def write_bom[BoardNet: Net](circuit: Circuit[BoardNet], path: Path) -> None:
    """Write one row per bought part, for review and for the release checks."""
    circuit.validate()
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            (
                "Reference",
                "Product",
                "Manufacturer",
                "Part number",
                "Package",
                "Datasheet",
                "Purpose",
            )
        )
        for part in bought_parts(circuit):
            product = part.definition.product
            writer.writerow(
                (
                    part.reference,
                    product.key,
                    product.manufacturer,
                    product.part_number,
                    product.package,
                    product.datasheet,
                    part.purpose,
                )
            )


def shopping_list() -> str:
    """Every loose part to buy for one board, as a Markdown table."""
    keys = [
        key for part in OFF_BOARD_QUANTITIES for key in (part, *_alternatives(part))
    ]
    checked = min(COMPONENTS[key].sourcing.checked for key in keys)
    return (
        "# Shopping list for the parts off the board\n\n"
        "Quantities are for one board. The assembler buys the parts on the board from "
        "`assembly-bom.csv`; they are not repeated here. Not on this list either: the "
        "three printed parts, a little glue for the shims and the magnets, and the "
        "tools. See docs/fabrication.md and docs/assembly.md.\n\n"
        f"The shop pages were read on {checked}. Read them again on the day of the "
        "order, and make the check that a substitute asks for before you buy it.\n\n"
        "| Name | Part | Per board | Sold as | Shop and order code | Substitute | Note "
        "|\n|---|---|---|---|---|---|---|\n" + "".join(map(_shopping_row, keys))
    )


def _alternatives(part: str) -> tuple[str, ...]:
    """The approved parts that may be bought instead of ``part``."""
    return tuple(key for key, replaced in ALTERNATIVES.items() if replaced == part)


def _shopping_row(key: str) -> str:
    spec = COMPONENTS[key]
    replaced = ALTERNATIVES.get(key)
    shops = (
        f"{source.distributor} {source.order_code}" for source in spec.sourcing.sources
    )
    cells = (
        f"`{key}`",
        f"{spec.description} ({spec.manufacturer}, {spec.mpn})",
        str(OFF_BOARD_QUANTITIES[replaced or key]),
        spec.purchase_unit,
        _LINE_BREAK.join(shops) or "any shop",
        _LINE_BREAK.join(spec.sourcing.substitutes),
        f"Buy instead of `{replaced}`, not as well."
        if replaced
        else NOTES.get(key, ""),
    )
    return f"| {' | '.join(cell.replace('|', '/') for cell in cells)} |\n"
