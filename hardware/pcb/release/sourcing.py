"""Whether the parts can be bought, judged from what the shops' pages said.

The rule of the design: every part is active or standard hardware, one shop showed enough
for five boards, and its pages were read within 30 days. A second shop showed enough as
well, or a substitute is named. Any shop counts, because PCBWay buys from DigiKey, Mouser,
LCSC and others.
"""

import re
from collections import Counter
from collections.abc import Container, Iterable, Iterator
from dataclasses import dataclass
from datetime import date, timedelta

from shared.components import COMPONENTS, ComponentSpec
from shared.kit import ALTERNATIVES, OFF_BOARD_QUANTITIES
from shared.sourcing import Lifecycle, Source

BOARDS = 5  # The least that PCBWay names for a board with its parts.
MAX_AGE = timedelta(days=30)
# The contract keeps traps beside the substitutes, such as 'never an "A" version'.
_WARNING = "never "


@dataclass(frozen=True)
class Demand:
    """How many pieces of an approved part one board takes."""

    spec: ComponentSpec
    pieces: int


def board_demands(products: Iterable[str]) -> tuple[Demand, ...]:
    """Count the parts on the board, given the product key of each placed one."""
    counts = Counter(products)
    if unknown := sorted(counts.keys() - COMPONENTS.keys()):
        raise ValueError(f"{', '.join(unknown)}: not in the list of approved parts")
    return tuple(Demand(COMPONENTS[key], pieces) for key, pieces in counts.items())


def kit_demands() -> tuple[Demand, ...]:
    """The loose parts of one board, and the approved parts that may replace them."""
    pieces = dict(OFF_BOARD_QUANTITIES) | {
        key: OFF_BOARD_QUANTITIES[replaced] for key, replaced in ALTERNATIVES.items()
    }
    return tuple(Demand(COMPONENTS[key], quantity) for key, quantity in pieces.items())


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
    if not sourcing.sources:
        return  # The contract allows this for standard hardware only.
    if sourcing.lifecycle is Lifecycle.NOT_STATED and not accepted:
        yield "no page says that the part is active"
    yield from _supply_findings(demand)
    yield from _age_findings(sourcing.checked, today)


def _supply_findings(demand: Demand) -> Iterator[str]:
    """A shop counts when it has the whole quantity; stocks are not added up."""
    sourcing, needed = demand.spec.sourcing, BOARDS * demand.pieces
    shops = [
        source.distributor
        for source in sourcing.sources
        if _shows(source, needed, demand.spec)
    ]
    has_substitute = any(not text.startswith(_WARNING) for text in sourcing.substitutes)
    if not shops:
        yield f"no shop shows the {needed} pieces that {BOARDS} boards take"
    if len(shops) < 2 and not has_substitute:
        only = f"only {shops[0]} shows enough, and " if shops else ""
        yield f"{only}no substitute is named"


def _shows(source: Source, needed: int, spec: ComponentSpec) -> bool:
    """Whether a page promises enough. "In stock" without a number means one pack."""
    if source.stock is not None:
        return source.stock >= needed
    pack = re.search(r"\d+", spec.purchase_unit)
    return (int(pack[0]) if pack else 1) >= needed


def _age_findings(read: date, today: date) -> Iterator[str]:
    age = today - read
    if age < timedelta():
        yield f"its pages were read on {read}, which is to come"
    elif age > MAX_AGE:
        yield f"its pages were read {age.days} days ago, on {read}"
