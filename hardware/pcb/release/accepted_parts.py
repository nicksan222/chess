"""The parts that the owner buys although no page says that they are still made.

Only the owner adds an entry, on their own word: whoever writes one for them decides about
their money. An entry answers this one question. Stock, a second shop or substitute and
the age of the pages are judged as for every other part.
"""

from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from types import MappingProxyType

from shared.sourcing import Lifecycle

from .sourcing import Demand


@dataclass(frozen=True, slots=True)
class Acceptance:
    """Why the owner takes the risk, and the day on which they decided it."""

    reason: str
    decided: date

    def __post_init__(self) -> None:
        if not self.reason.strip():
            raise ValueError("an accepted part needs the owner's reason")


# The owner was asked about these seven parts by name, for two or three prototypes.
_FOR_THE_PROTOTYPES = Acceptance("Accept risks & parts", date(2027, 1, 1))

# By the key of the part.
ACCEPTED_PARTS: Mapping[str, Acceptance] = MappingProxyType(
    dict.fromkeys(
        (
            "PI_SOCKET",
            "PIECE_MAGNET",
            "RES_18K_PRECISION",
            "RES_5K1_PRECISION",
            "SK9822",
            "THREADED_INSERT",
            "TOUCHSCREEN",
        ),
        _FOR_THE_PROTOTYPES,
    )
)


def acceptance_findings(
    accepted: Mapping[str, Acceptance], demands: Iterable[Demand]
) -> Iterator[str]:
    """Name every entry that answers no open question.

    Left in place, it would accept the part unseen when the question comes up later.
    """
    lifecycles = {demand.spec.key: demand.spec.sourcing.lifecycle for demand in demands}
    for key in accepted:
        lifecycle = lifecycles.get(key)
        if lifecycle is None:
            yield f"{key}: remove its acceptance, because no board takes the part"
        elif lifecycle is not Lifecycle.NOT_STATED:
            yield f"{key}: remove its acceptance, because the part is {lifecycle}"


def acceptance_notes(accepted: Mapping[str, Acceptance]) -> tuple[str, ...]:
    """What the owner took on, for everyone who reads the answer."""
    return tuple(
        f"{key}: accepted by the owner on {acceptance.decided}: {acceptance.reason}"
        for key, acceptance in accepted.items()
    )
