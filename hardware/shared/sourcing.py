"""Where an approved part was seen on sale, and when.

Role: `ComponentSpec.sourcing` holds one `Sourcing` per part, so the BOM can print order
codes and a reviewer can tell a number that was read from one that was guessed. Stock and
lifecycle are the pages' words on the day in `checked`; read them again before an order.
A part on the board also records how JLCPCB draws it, because JLCPCB places its drawing.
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

    LCSC = "LCSC"  # JLCPCB assembles from the same codes.
    DIGIKEY = "DigiKey"
    ADAFRUIT = "Adafruit"
    PISHOP_US = "PiShop.us"
    PISHOP_CA = "PiShop.ca"
    THREE_D_JAKE = "3DJake"
    SUPERMAGNETE = "supermagnete"
    HQONLINE = "HQonline"
    WAVESHARE = "Waveshare"
    LITTLE_BIRD = "Little Bird Electronics"
    RUTHEX = "ruthex"


# The shape of a real order code, for the shops that have a fixed one.
_ORDER_CODES = {
    Distributor.LCSC: re.compile(r"C\d+"),
    Distributor.DIGIKEY: re.compile(r"\S+-ND"),
    Distributor.HQONLINE: re.compile(r"[A-Z]{2}\d+"),
    Distributor.WAVESHARE: re.compile(r"\d+"),
    Distributor.LITTLE_BIRD: re.compile(r"[A-Z]+-\S+"),  # The maker's initials first.
    Distributor.RUTHEX: re.compile(r"(\d+x)?GE-\S+"),  # "50x": fifty bags at once.
}
_ANY_ORDER_CODE = re.compile(r"\S+")


@dataclass(frozen=True, slots=True)
class LibraryTurn:
    """How far JLCPCB's own drawing of a part is turned against our land pattern.

    JLCPCB places the drawing that its parts library holds under the LCSC code. To read a
    turn, compare pad 1 and the outline of both drawings, seen from above the component.
    The origin of JLCPCB's drawing must be the middle of its pads, because `positions.csv`
    names that point.

    The library is EasyEDA's: ``packageDetail`` in the answer of
    https://easyeda.com/api/products/<LCSC code>/components. It counts from ``head.x`` and
    ``head.y`` in steps of 0.254 mm, with Y downwards. Its drawings change, so a turn is
    only as good as the day it was read.
    """

    degrees: int  # Counterclockwise, from JLCPCB's drawing to our land pattern.
    read: date

    def __post_init__(self) -> None:
        """Refuse an angle at which no library draws a part."""
        if self.degrees not in (0, 90, 180, 270):
            raise ValueError("a library turn is 0, 90, 180 or 270 degrees")


@dataclass(frozen=True, slots=True)
class Source:
    """One shop's own code for the part and the stock its page showed."""

    distributor: Distributor
    order_code: str
    stock: int | None  # None: the page says "in stock" without a number.
    # Needed for the LCSC code of a part on the board. None: nobody compared the drawings.
    library_turn: LibraryTurn | None = None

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
    # Accepted replacements in order of preference, each with its condition. A
    # substitute is never fitted without the check its text asks for.
    substitutes: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Only standard hardware may lack a named shop."""
        if not self.sources and self.lifecycle is not Lifecycle.STANDARD:
            raise ValueError("a part that is not standard hardware needs a distributor")
        shops = [source.distributor for source in self.sources]
        if len(shops) != len(set(shops)):
            raise ValueError("a distributor is listed twice")
