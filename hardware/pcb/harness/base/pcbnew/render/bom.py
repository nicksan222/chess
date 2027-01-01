"""What to buy for one product: the parts on its board, and the loose parts beside it.

Bare copper, such as a test pad, is placed like a part but nobody buys or fits it, so it
appears in no list.
"""

import csv
from collections.abc import Iterable, Iterator
from enum import StrEnum
from pathlib import Path
from typing import cast

from shared.components import (
    COMPONENTS,
    DISPLAY_RIBBON,
    MICRO_SD,
    PIECE_MAGNET,
    POWER_SUPPLY,
    RASPBERRY_PI,
    TOUCHSCREEN,
    ComponentSpec,
)
from shared.kit import OFF_BOARD_QUANTITIES

from ...circuit import Circuit
from ...component import BoardComponent
from ...net import Net

# The columns of PCBWay's sample list. A star marks what it cannot do without.
BOM_COLUMNS = (
    "Item #",
    "*Designator",
    "*Qty",
    "Manufacturer",
    "*Mfg Part #",
    "Description / Value",
    "*Package/Footprint",
    "Type",
    "Your Instructions / Notes",
)
# The substitutes that this order accepts, by the first words of their text in the part's file.
# Every other one needs an answer from us.
NEEDS_NO_QUESTION = {
    RASPBERRY_PI.key: ("Raspberry Pi 4 Model B",),
    MICRO_SD.key: ("Kingston", "Samsung", "SanDisk"),
    POWER_SUPPLY.key: (
        "Raspberry Pi SC0218",
        "the same supply with another mains plug",
    ),
    DISPLAY_RIBBON.key: ("Adafruit 4943",),
}
# What a buyer has to know about a loose part beyond what its data says.
NOTES = {
    RASPBERRY_PI.key: (
        "We want the 4 Model B: please ask about another model only if nobody can deliver it."
    ),
    MICRO_SD.key: "Any other genuine Class 10 card of 32 GB or more needs no question either.",
    POWER_SUPPLY.key: "With the mains plug of the country of delivery.",
    TOUCHSCREEN.key: (
        "Elecrow DLS30035B is called DLS30035B1 in its specification. "
        "Buy one spare for the whole order."
    ),
    DISPLAY_RIBBON.key: (
        "Adafruit 4943 is the usual type, for example from The Pi Hut (105619): please measure "
        "the first one as the request says. Or have the ribbon made to this description. Buy one "
        "spare for the whole order."
    ),
    PIECE_MAGNET.key: "For the chess pieces: pack them loose.",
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


def shop_codes(spec: ComponentSpec) -> tuple[str, ...]:
    """Every shop that was seen to sell the part, with its own code for it."""
    return tuple(
        f"{source.distributor} {source.order_code}" for source in spec.sourcing.sources
    )


def buying_notes(spec: ComponentSpec) -> Iterator[str]:
    """Where to buy a product, and what may or must not replace it."""
    yield f"{', '.join(shop_codes(spec)) or 'Any shop'}."
    # After a colon the contract gives its reasons, which nobody needs for buying.
    texts = [text.partition(":")[0] for text in spec.sourcing.substitutes]
    warnings = [text for text in texts if text.startswith("never ")]
    accepted = [
        text for text in texts if text.startswith(NEEDS_NO_QUESTION.get(spec.key, ()))
    ]
    if accepted:
        yield f"Needs no question: {' / '.join(accepted)}."
    if substitutes := [text for text in texts if text not in warnings + accepted]:
        yield f"Substitutes, ask us first: {' / '.join(substitutes)}."
    yield from (f"N{warning[1:]}." for warning in warnings)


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


def loose_part_rows() -> Iterator[tuple[object, ...]]:
    """Everything to buy for one product that is not soldered to its board."""
    for item, (key, quantity) in enumerate(OFF_BOARD_QUANTITIES.items(), start=1):
        spec = COMPONENTS[key]
        yield (
            item,
            key,
            quantity,
            spec.manufacturer,
            spec.mpn,
            spec.description,
            spec.package,
            "Loose",
            " ".join(_loose_part_notes(spec)),
        )


def _loose_part_notes(spec: ComponentSpec) -> Iterator[str]:
    yield from buying_notes(spec)
    if spec.purchase_unit != "each":
        yield f"Sold as: {spec.purchase_unit}."
    if note := NOTES.get(spec.key):
        yield note


def write_table(
    path: Path, columns: tuple[str, ...], rows: Iterable[tuple[object, ...]]
) -> None:
    # Read every row first: the list of positions replaces the file it is made from.
    content = tuple(rows)
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(content)
