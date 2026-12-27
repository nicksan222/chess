"""Copper of the LED chain: straight links along a row, side lanes at each turn."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise
from typing import TYPE_CHECKING

from pcb.board.layout import standard_via
from pcb.board.stackup import INNER_SIGNALS
from pcb.harness import CopperLayer, CopperPath, DirectLink, Point, RouteStage
from pcb.harness.components.resistor import ResistorPin
from shared.electronics import Sk9822Pin

if TYPE_CHECKING:
    from pcb.board.board import Board
    from pcb.harness import BoardComponent, Endpoint, Net


@dataclass(frozen=True)
class Lane:
    """Where a turn climbs to the next row: this far outside the receiving LED's pad."""

    reach_mm: float
    layer: CopperLayer = CopperLayer.TOP


@dataclass(frozen=True)
class Contact:
    """One pin at the end of a link, with the facts that its copper needs."""

    net: Net
    endpoint: Endpoint
    position: Point

    @classmethod
    def of[Pin: StrEnum](cls, part: BoardComponent[Pin], pin: Pin) -> Contact:
        return cls(part.net(pin), part.endpoint(pin), part.pin_position(pin))


# The data and clock lanes of a turn. On the left, data leaves the LED below clock and
# has to cross it, so it climbs on an inner layer; both lanes pass the turn resistor.
RIGHT_LANES = (Lane(1.75), Lane(3.0))
LEFT_LANES = (Lane(6.0, INNER_SIGNALS[0]), Lane(7.0))


def chain_copper(board: Board) -> RouteStage:
    """Follow the actual LED chain: direct links in a row, side lanes at each turn."""
    links: list[DirectLink] = []
    turns: list[RouteStage] = []
    for (square, source), (_, receiver) in pairwise(board.leds.items()):
        data = Contact.of(source, Sk9822Pin.DATA_OUT)
        clock = Contact.of(source, Sk9822Pin.CLOCK_OUT)
        data_in = Contact.of(receiver, Sk9822Pin.DATA_IN)
        clock_in = Contact.of(receiver, Sk9822Pin.CLOCK_IN)
        if source.placement.y_mm == receiver.placement.y_mm:
            links.append(DirectLink(data.net, data.endpoint, data_in.endpoint))
            links.append(DirectLink(clock.net, clock.endpoint, clock_in.endpoint))
            continue
        if resistor := board.led_turn_terminations.get(square):
            from_led = resistor.endpoint(ResistorPin.TERMINAL_B)
            turns.append(RouteStage((CopperPath(data.net, (data.endpoint, from_led)),)))
            data = Contact.of(resistor, ResistorPin.TERMINAL_A)
        data_lane, clock_lane = RIGHT_LANES if source.placement.x_mm > 0 else LEFT_LANES
        turns.append(_turn(data, data_in, data_lane))
        turns.append(_turn(clock, clock_in, clock_lane))
    return RouteStage(
        paths=tuple(path for turn in turns for path in turn.paths),
        vias=tuple(via for turn in turns for via in turn.vias),
        links=tuple(sorted(links, key=lambda link: link.net.label)),
    )


def _turn(driver: Contact, receiver: Contact, lane: Lane) -> RouteStage:
    """Go out to the lane, along it to the next row, and back in to the LED."""
    outward = lane.reach_mm if receiver.position.x_mm > 0 else -lane.reach_mm
    x = receiver.position.x_mm + outward
    start, end = Point(x, driver.position.y_mm), Point(x, receiver.position.y_mm)
    changes_layer = lane.layer is not CopperLayer.TOP
    return RouteStage(
        paths=(
            CopperPath(driver.net, (driver.endpoint, start)),
            CopperPath(driver.net, (end, receiver.endpoint)),
            CopperPath(driver.net, (start, end), layer=lane.layer),
        ),
        vias=tuple(standard_via(driver.net, point) for point in (start, end))
        if changes_layer
        else (),
    )
