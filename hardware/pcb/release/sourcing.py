"""Whether the parts can be bought, judged from what the shops' pages said.

The rule of the design: every part is active or standard hardware, has two shops or a
named substitute, was in stock for ten boards, and its pages were read within 30 days. A
part that one shop sells is therefore accepted once a substitute is named. For a part on
the board, the drawing in JLCPCB's library is one of those pages.
"""

import re
from collections import Counter
from collections.abc import Container, Iterable, Iterator
from dataclasses import dataclass
from datetime import date, timedelta

from shared.components import COMPONENTS, ComponentSpec
from shared.kit import ALTERNATIVES, OFF_BOARD_QUANTITIES
from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

BOARDS = 10
MAX_AGE = timedelta(days=30)
# The contract keeps traps beside the substitutes, such as 'never an "A" version'.
_WARNING = "never "


@dataclass(frozen=True)
class Demand:
    """How many pieces of an approved part one board takes, and who buys them."""

    spec: ComponentSpec
    pieces: int
    assembled: bool  # The assembler fits it and takes it from LCSC, nowhere else.


def board_demands(products: Iterable[str]) -> tuple[Demand, ...]:
    """Count the parts on the board, given the product key of each placed one."""
    counts = Counter(products)
    if unknown := sorted(counts.keys() - COMPONENTS.keys()):
        raise ValueError(f"{', '.join(unknown)}: not in the list of approved parts")
    return tuple(
        Demand(COMPONENTS[key], pieces, assembled=True)
        for key, pieces in counts.items()
    )


def kit_demands() -> tuple[Demand, ...]:
    """The loose parts of one board, and the approved parts that may replace them."""
    pieces = dict(OFF_BOARD_QUANTITIES) | {
        key: OFF_BOARD_QUANTITIES[replaced] for key, replaced in ALTERNATIVES.items()
    }
    return tuple(
        Demand(COMPONENTS[key], quantity, assembled=False)
        for key, quantity in pieces.items()
    )


def sourcing_findings(
    demands: Iterable[Demand], today: date, accepted: Container[str] = ()
) -> Iterator[str]:
    """Name every part that breaks the rule on the given day.

    ``accepted`` holds the keys of the parts that the owner takes although no page calls
    them active, as `accepted_parts.py` lists them.
    """
    for demand in demands:
        key = demand.spec.key
        for finding in _part_findings(demand, today, accepted=key in accepted):
            yield f"{key}: {finding}"


def _part_findings(demand: Demand, today: date, *, accepted: bool) -> Iterator[str]:
    sourcing = demand.spec.sourcing
    if demand.assembled:
        shops = tuple(
            source
            for source in sourcing.sources
            if source.distributor is Distributor.LCSC
        )
        if not shops:
            yield "LCSC has no code for a board part"
            return
    else:
        shops = sourcing.sources
    if not shops:
        return  # The contract allows this for standard hardware only.
    if sourcing.lifecycle is Lifecycle.NOT_STATED and not accepted:
        yield "no page says that the part is active"
    yield from _supply_findings(sourcing)
    yield from _stock_findings(demand, shops)
    yield from _age_findings("its pages were", sourcing.checked, today)
    for source in shops:
        if demand.assembled and source.library_turn:
            yield from _age_findings(
                "JLCPCB's drawing was", source.library_turn.read, today
            )


def _supply_findings(sourcing: Sourcing) -> Iterator[str]:
    substitutes = [
        text for text in sourcing.substitutes if not text.startswith(_WARNING)
    ]
    if len(sourcing.sources) >= 2 or substitutes:
        return
    shop = ", ".join(source.distributor for source in sourcing.sources)
    yield f"sold by {shop} alone, and no substitute is named"


def _stock_findings(demand: Demand, shops: tuple[Source, ...]) -> Iterator[str]:
    """One shop must have the whole quantity; stocks are not added up."""
    needed = BOARDS * demand.pieces
    if any(_shows(source, needed, demand.spec) for source in shops):
        return
    subject = "LCSC does not show" if demand.assembled else "no shop shows"
    yield f"{subject} the {needed} pieces that {BOARDS} boards take"


def _shows(source: Source, needed: int, spec: ComponentSpec) -> bool:
    """Whether a page promises enough. "In stock" without a number means one pack."""
    if source.stock is not None:
        return source.stock >= needed
    pack = re.search(r"\d+", spec.purchase_unit)
    return (int(pack[0]) if pack else 1) >= needed


def _age_findings(subject: str, read: date, today: date) -> Iterator[str]:
    age = today - read
    if age < timedelta():
        yield f"{subject} read on {read}, which is to come"
    elif age > MAX_AGE:
        yield f"{subject} read {age.days} days ago, on {read}"
