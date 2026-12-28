"""Whether the print shows how each part has to be turned.

The builder compares the parts with these marks. A large capacitor that is turned round can
burst. The names, the texts and the outlines of the parts are not compared.
"""

from collections.abc import Iterator
from enum import StrEnum
from typing import cast

from pcb.harness.base.circuit import Circuit
from pcb.harness.base.component import BoardComponent
from pcb.harness.base.geometry import Side
from pcb.harness.base.net import Net

from .gaps import gaps_between
from .gerber import GerberFile
from .lands import file_place
from .shapes import SAME_PLACE_MM, Place, Shape, words


def legend_findings[BoardNet: Net](
    legend: GerberFile, side: Side, circuit: Circuit[BoardNet]
) -> Iterator[str]:
    """Look for ink in the middle of every dot at pin 1 and of every plus sign."""
    marks = _marks(circuit, side)
    inked = {
        mark
        for mark, _ in gaps_between(
            [Shape((at,)) for at in marks.values()],
            [item.shape for item in legend.items],
            SAME_PLACE_MM,
        )
    }
    for number, (name, at) in enumerate(marks.items()):
        if number not in inked:
            yield f"{legend.name}: no {name}, {words(at)}"


def _marks[BoardNet: Net](circuit: Circuit[BoardNet], side: Side) -> dict[str, Place]:
    outline = circuit.outline
    assert outline is not None
    return {
        f"{sign} of {part.reference}": file_place(outline, part.drawing_point(point))
        for part in cast(tuple[BoardComponent[StrEnum], ...], circuit.components())
        if part.placement.side is side
        for sign, point in (
            ("dot at pin 1", part.definition.markings.pin_one),
            ("plus sign", part.definition.markings.polarity),
        )
        if point is not None
    }
