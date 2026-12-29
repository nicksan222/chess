"""Tracks and vias in the coordinates of the shared contract, for the strip.

The strip's lanes and landmarks count from the centre of the playing area, as the data
sheet does. `track` and `via` turn them into copper of the board, and `StripPads` finds
the pads that a track starts or ends on, so that no place of a part is written twice.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, replace
from math import dist
from typing import TYPE_CHECKING

from pcb.board.design_rules import BOARD_COPPER, strip_rules
from pcb.board.placement import board_point
from pcb.components.connectors.copper_test_pad import CopperTestPad, CopperTestPadPin
from pcb.harness import CopperLayer, CopperPath, Net, NetConnection, RouteStage, Via
from shared import dimensions

if TYPE_CHECKING:
    from enum import StrEnum

    from pcb.board.board import Board
    from pcb.board.nets import BoardNet
    from pcb.harness import BoardComponent, Endpoint, Point
    from shared.electronics.references import ComponentReference

# Board millimetres from the centre of the playing area, as in the shared contract.
type Position = tuple[float, float]

TOP, BOTTOM = CopperLayer.TOP, CopperLayer.BOTTOM


@dataclass(frozen=True)
class CopperSize:
    """Track width and via of one kind of line."""

    track_mm: float
    via_mm: float
    drill_mm: float


_STRIP = strip_rules()
STRIP_COPPER = CopperSize(0.20, _STRIP.via_diameter_mm, _STRIP.via_drill_mm)
# The clock and the data of the screen, from one series resistor to the other.
SCREEN_CLOCK_COPPER = replace(STRIP_COPPER, track_mm=_STRIP.track_width_mm)
# The larger via of the squares, for supplies.
POWER_COPPER = CopperSize(
    BOARD_COPPER.track_width_mm, BOARD_COPPER.via_diameter_mm, BOARD_COPPER.via_drill_mm
)


@dataclass(frozen=True)
class StripPad:
    """One pad of a part of the strip, as the end of a track."""

    endpoint: Endpoint
    at: Position

    @property
    def x(self) -> float:
        return self.at[0]

    @property
    def y(self) -> float:
        return self.at[1]


class StripPads:
    """Finds the pads and ports of the strip's parts."""

    def __init__(self, board: Board) -> None:
        self._parts = board.strip_parts
        self._probes = tuple(
            part for part in board.components() if isinstance(part, CopperTestPad)
        )

    def on(self, reference: ComponentReference, net: BoardNet) -> StripPad:
        """The only pad of a part that is on this net."""
        return _pad_on(self._parts[reference], net)

    def pin(self, reference: ComponentReference, pin: StrEnum) -> StripPad:
        return pad_of(self._parts[reference], pin)

    def probe(self, net: BoardNet) -> StripPad:
        """The only test pad of this net."""
        (part,) = (
            part for part in self._probes if part.net(CopperTestPadPin.PAD) is net
        )
        return pad_of(part, CopperTestPadPin.PAD)

    def port(self, reference: ComponentReference, name: str) -> Position:
        """Where copper that belongs to the package itself ends."""
        return _shared(self._parts[reference].port(name))


def _pad_on[Pin: StrEnum](part: BoardComponent[Pin], net: BoardNet) -> StripPad:
    (pin,) = (
        pin
        for pin, connection in part.pins.items()
        if isinstance(connection, NetConnection) and connection.net is net
    )
    return pad_of(part, pin)


def pad_of[Pin: StrEnum](part: BoardComponent[Pin], pin: Pin) -> StripPad:
    return StripPad(part.endpoint(pin), _shared(part.pin_position(pin)))


def _shared(point: Point) -> Position:
    return point.x_mm, point.y_mm + dimensions.PCB_CENTER_OFFSET_Y_MM


def by_column(start: Position, column_x: float, end: Position) -> tuple[Position, ...]:
    """At 45 degrees into a column, along it, and at 45 degrees out of it to the end."""
    towards = 1 if end[1] > start[1] else -1
    return (
        start,
        (column_x, start[1] + towards * abs(column_x - start[0])),
        (column_x, end[1] - towards * abs(end[0] - column_x)),
        end,
    )


def track(
    net: BoardNet,
    layer: CopperLayer,
    *corners: Position | StripPad,
    size: CopperSize = STRIP_COPPER,
    width_mm: float | None = None,
) -> CopperPath:
    """A track through some places. One on top of the place before it adds nothing."""
    places = [c.at if isinstance(c, StripPad) else c for c in corners]
    kept = [
        corner
        for index, corner in enumerate(corners)
        if index == 0 or dist(places[index - 1], places[index]) > 0.001
    ]
    points = tuple(
        corner.endpoint if isinstance(corner, StripPad) else board_point(*corner)
        for corner in kept
    )
    return CopperPath(net, points, layer, width_mm or size.track_mm)


def via(net: BoardNet, at: Position, size: CopperSize = STRIP_COPPER) -> Via[Net]:
    return Via(net, board_point(*at), size.via_mm, size.drill_mm)


def joined(stages: Iterable[RouteStage]) -> RouteStage:
    """Put pieces of copper that belong together into one routing stage."""
    parts = tuple(stages)
    return RouteStage(
        paths=tuple(path for part in parts for path in part.paths),
        vias=tuple(via for part in parts for via in part.vias),
        links=tuple(link for part in parts for link in part.links),
    )
