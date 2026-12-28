"""Put a mistake into a finished board for the length of a ``with`` block.

A new board takes half a second to build. These faults are undone instead, so that a test can
try many of them on one board.
"""

from collections.abc import Generator, Mapping
from contextlib import contextmanager
from enum import StrEnum

from pcb.board.nets import UNUSED, BoardNet
from pcb.board.tests.reading import OPEN, placed_parts, rewire
from pcb.harness import BoardComponent, Circuit
from pcb.harness.components.resistor import Resistor


def _part(circuit: Circuit[BoardNet], reference: str) -> BoardComponent[StrEnum]:
    return next(part for part in placed_parts(circuit) if part.reference == reference)


@contextmanager
def miswired(circuit: Circuit[BoardNet], pins: Mapping[str, str]) -> Generator[None]:
    """Join pins, written as "U74.2", to other nets by their label, or to none."""
    before = {name: _part(circuit, name.split(".")[0]) for name in pins}
    wiring = {part.reference: part.pins for part in before.values()}
    for name, net in pins.items():
        part, number = before[name], name.split(".")[1]
        pin = part.definition.pin_type(number)
        rewire(part, {pin: UNUSED if net == OPEN else BoardNet(net)})
    try:
        yield
    finally:
        for part in before.values():
            object.__setattr__(part, "pins", wiring[part.reference])


@contextmanager
def with_resistance(
    circuit: Circuit[BoardNet], reference: str, ohms: float
) -> Generator[None]:
    """Fit another value on the place of a resistor."""
    resistor = _part(circuit, reference)
    assert isinstance(resistor, Resistor)
    fitted = resistor.resistance_ohms
    object.__setattr__(resistor, "resistance_ohms", ohms)
    try:
        yield
    finally:
        object.__setattr__(resistor, "resistance_ohms", fitted)
