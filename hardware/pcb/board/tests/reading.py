"""Read a circuit as plain text, the form in which the tests write it out, or break it.

A pin is written as in the schematic, "U74.2": reference, dot, pin number of the package.
"""

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType
from typing import cast

from pcb.harness import (
    BoardComponent,
    Circuit,
    Endpoint,
    Net,
    NetConnection,
    NoConnect,
    Placement,
    Point,
)

OPEN = "open"


def pin_name(endpoint: Endpoint) -> str:
    return f"{endpoint.reference}.{endpoint.pin}"


def placed_parts[BoardNet: Net](
    circuit: Circuit[BoardNet],
) -> tuple[BoardComponent[StrEnum], ...]:
    """Every part with its place and its definition."""
    return cast(tuple[BoardComponent[StrEnum], ...], circuit.components())


def pins_on[BoardNet: Net](circuit: Circuit[BoardNet], net: BoardNet) -> set[str]:
    """Every pin that a net joins."""
    return {pin_name(endpoint) for endpoint in circuit.net_members(net)}


def nets_of[BoardNet: Net](
    circuit: Circuit[BoardNet], reference: str
) -> dict[str, str]:
    """What each pin of one part joins, by pin number."""
    part = next(part for part in placed_parts(circuit) if part.reference == reference)
    return {
        endpoint.pin: connection.net.label
        if isinstance(connection, NetConnection)
        else OPEN
        for endpoint, connection in part.pin_connections()
    }


def square_under(place: Point | Placement) -> str:
    """The square at a place on the board, counted from the lower left corner.

    That corner is H1. The board is 80 mm deeper than the playing area, so the middle of
    the squares lies 40 mm above the middle of the board.
    """
    column, row = (place.x_mm + 160) // 40, (place.y_mm - 40 + 160) // 40
    return f"{'HGFEDCBA'[int(row)]}{int(column) + 1}"


def rewire[Pin: StrEnum](
    part: BoardComponent[Pin], changes: Mapping[Pin, Net | NoConnect]
) -> None:
    """Miswire a finished part on purpose, to show that a check notices it."""
    pins = dict(part.pins)
    for pin, joined in changes.items():
        pins[pin] = NetConnection(joined) if isinstance(joined, Net) else joined
    object.__setattr__(part, "pins", MappingProxyType(pins))
