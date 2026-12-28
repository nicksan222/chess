"""Connect this board's explicit catalog to reusable harness checks.

Only this adapter imports the board catalog. Check implementations accept
definitions or registries explicitly, so another board can use them too.
"""

from collections.abc import Iterable

from pcb.components.catalog import PCB_DEFINITIONS
from shared.components import APPROVED_COMPONENTS, ComponentSpec
from shared.sourcing import Lifecycle


def datasheet_references() -> tuple[tuple[str, str], ...]:
    """The document of every part that is bought, and of every one that is drawn.

    Bare copper pads belong to the board itself, so nobody publishes one for them.
    """
    return bought_documents(APPROVED_COMPONENTS) + tuple(
        (definition.product.key, definition.product.datasheet)
        for definition in PCB_DEFINITIONS
        if not definition.bare_copper
    )


def bought_documents(parts: Iterable[ComponentSpec]) -> tuple[tuple[str, str], ...]:
    """The document of each part, empty where one is missing.

    A screw made to a public standard has no maker and therefore no document. Every
    other part needs one, and so does standard hardware for which one was recorded.
    """
    return tuple(
        (part.key, part.datasheet)
        for part in parts
        if part.datasheet or part.sourcing.lifecycle is not Lifecycle.STANDARD
    )
