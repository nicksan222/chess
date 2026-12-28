"""Copper of the LED chain: straight links along a row, side lanes at each turn.

All of it lies on top, above one unbroken ground plane.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise
from math import sqrt
from typing import TYPE_CHECKING

from pcb.board.design_rules import BOARD_COPPER
from pcb.board.layout import screw_holes
from pcb.harness import CopperPath, DirectLink, Point, RouteStage
from pcb.harness.components.resistor import ResistorPin
from shared.electronics import Sk9822Pin

if TYPE_CHECKING:
    from pcb.board.board import Board
    from pcb.harness import BoardComponent, Endpoint, Net


@dataclass(frozen=True)
class Contact:
    """One pin at the end of a link, with the facts that its copper needs."""

    net: Net
    endpoint: Endpoint
    position: Point

    @classmethod
    def of[Pin: StrEnum](cls, part: BoardComponent[Pin], pin: Pin) -> Contact:
        return cls(part.net(pin), part.endpoint(pin), part.pin_position(pin))


# Where data and clock climb to the next row: this far outside the receiving LED's pads.
# On the right, data runs inside clock. On the left it runs outside, past its resistor.
RIGHT_LANES_MM = (1.75, 3.0)
LEFT_LANES_MM = (5.0, 1.75)
# How far a link that bends round a screw stays outside the area kept for its washer.
SCREW_MARGIN_MM = 0.1


def chain_copper(board: Board) -> RouteStage:
    """Follow the actual LED chain: links along a row, side lanes at each turn."""
    links: list[DirectLink] = []
    bent: list[CopperPath] = []
    turns: list[CopperPath] = []
    for (square, source), (_, receiver) in pairwise(board.leds.items()):
        data = Contact.of(source, Sk9822Pin.DATA_OUT)
        clock = Contact.of(source, Sk9822Pin.CLOCK_OUT)
        data_in = Contact.of(receiver, Sk9822Pin.DATA_IN)
        clock_in = Contact.of(receiver, Sk9822Pin.CLOCK_IN)
        if source.placement.y_mm == receiver.placement.y_mm:
            for driver, input_ in ((data, data_in), (clock, clock_in)):
                if bends := _round_screws(driver.position, input_.position):
                    points = (driver.endpoint, *bends, input_.endpoint)
                    bent.append(CopperPath(driver.net, points))
                else:
                    links.append(
                        DirectLink(driver.net, driver.endpoint, input_.endpoint)
                    )
            continue
        if resistor := board.led_turn_terminations.get(square):
            from_led = resistor.endpoint(ResistorPin.TERMINAL_B)
            turns.append(CopperPath(data.net, (data.endpoint, from_led)))
            data = Contact.of(resistor, ResistorPin.TERMINAL_A)
        on_the_right = source.placement.x_mm > 0
        data_lane, clock_lane = RIGHT_LANES_MM if on_the_right else LEFT_LANES_MM
        turns.append(_turn(data, data_in, data_lane))
        turns.append(_turn(clock, clock_in, clock_lane))
    return RouteStage(
        paths=(*bent, *turns),
        links=tuple(sorted(links, key=lambda link: link.net.label)),
    )


def _round_screws(start: Point, end: Point) -> tuple[Point, ...]:
    """The corners of a level link that would pass too close to a board screw, or none.

    The link leaves its line just before the screw, passes it at the least distance and
    returns, with corners of 45 degrees.
    """
    y, towards = start.y_mm, 1 if end.x_mm > start.x_mm else -1
    corners: list[Point] = []
    for screw in screw_holes():
        assert screw.keepout_diameter_mm is not None
        reach = (
            screw.keepout_diameter_mm / 2
            + BOARD_COPPER.track_width_mm / 2
            + SCREW_MARGIN_MM
        )
        centre, away = screw.center, 1 if y > screw.center.y_mm else -1
        distance = abs(y - centre.y_mm)
        between = min(start.x_mm, end.x_mm) < centre.x_mm < max(start.x_mm, end.x_mm)
        if not between or distance >= reach:
            continue
        step = reach - distance
        outer = sqrt(reach**2 - distance**2)
        corners.extend(
            Point(centre.x_mm + towards * x, y + away * up)
            for x, up in (
                (-outer, 0),
                (step - outer, step),
                (outer - step, step),
                (outer, 0),
            )
        )
    return tuple(corners)


def _turn(driver: Contact, receiver: Contact, lane_mm: float) -> CopperPath:
    """Go out to the lane, along it to the next row, and back in to the LED."""
    x = receiver.position.x_mm
    x += lane_mm if x > 0 else -lane_mm
    return CopperPath(
        driver.net,
        (
            driver.endpoint,
            Point(x, driver.position.y_mm),
            Point(x, receiver.position.y_mm),
            receiver.endpoint,
        ),
    )
