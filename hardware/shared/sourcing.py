"""Where an approved part was seen on sale, and when.

Role: `ComponentSpec.sourcing` holds one `Sourcing` per part, so the BOM can print order
codes and a reviewer can tell a number that was read from one that was guessed. Stock and
lifecycle are the pages' words on the day in `checked`; read them again before an order.
"""

import re
from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class Lifecycle(StrEnum):
    """What the sources say about the part's future supply."""

    ACTIVE = "active"  # A distributor or the maker marks the part as active.
    NOT_STATED = "not stated"  # On sale, but no page says how long.
    # Made by many makers to a public standard, or bought by a written specification.
    STANDARD = "standard hardware"


class Distributor(StrEnum):
    """The shops whose pages were read."""

    LCSC = "LCSC"
    DIGIKEY = "DigiKey"
    ADAFRUIT = "Adafruit"
    PISHOP_US = "PiShop.us"
    THREE_D_JAKE = "3DJake"
    SUPERMAGNETE = "supermagnete"
    HQONLINE = "HQonline"
    PROTOSUPPLIES = "ProtoSupplies"
    ELECROW = "Elecrow"
    LITTLE_BIRD = "Little Bird Electronics"
    RUTHEX = "ruthex"


# The shape of a real order code, for the shops that have a fixed one.
_ORDER_CODES = {
    Distributor.LCSC: re.compile(r"C\d+"),
    Distributor.DIGIKEY: re.compile(r"\S+-ND"),
    Distributor.HQONLINE: re.compile(r"[A-Z]{2}\d+"),
    Distributor.PROTOSUPPLIES: re.compile(r"[A-Z]{3}-\d+"),
    Distributor.ELECROW: re.compile(r"[A-Z]{3}\d+[A-Z]"),
    Distributor.LITTLE_BIRD: re.compile(r"[A-Z]+-\S+"),  # The maker's initials first.
    Distributor.RUTHEX: re.compile(r"(\d+x)?GE-\S+"),  # "50x": fifty bags at once.
}
_ANY_ORDER_CODE = re.compile(r"\S+")


@dataclass(frozen=True, slots=True)
class Source:
    """One shop's own code for the part and the stock its page showed."""

    distributor: Distributor
    order_code: str
    stock: int | None  # None: the page says "in stock" without a number.

    def __post_init__(self) -> None:
        """Refuse a code that the named shop could not have issued."""
        pattern = _ORDER_CODES.get(self.distributor, _ANY_ORDER_CODE)
        if not pattern.fullmatch(self.order_code):
            raise ValueError(
                f"{self.order_code!r} is not a {self.distributor} order code"
            )
        if self.stock is not None and self.stock < 0:
            raise ValueError(f"{self.order_code}: stock must not be negative")


@dataclass(frozen=True, slots=True)
class Sourcing:
    """The evidence that one part can be bought."""

    checked: date  # The day the pages were read.
    lifecycle: Lifecycle
    sources: tuple[Source, ...]
    # What may replace the part, the best one first. This is the rule, and every other text only
    # points to it: a substitute that is named here without a condition fits by its data sheet
    # and may be fitted. One with a condition needs that check first. "any" begins a description:
    # a part that meets all of it fits. "never" begins a warning. A condition stands before the
    # colon. What follows the colon gives reasons and evidence, and is left out of the parts list
    # for the assembler.
    substitutes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Only standard hardware may lack a named shop."""
        if not self.sources and self.lifecycle is not Lifecycle.STANDARD:
            raise ValueError("a part that is not standard hardware needs a distributor")
        shops = [source.distributor for source in self.sources]
        if len(shops) != len(set(shops)):
            raise ValueError("a distributor is listed twice")
