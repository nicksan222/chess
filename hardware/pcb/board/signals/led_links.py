"""The links from LED to LED, 63 for data and 63 for the clock, as lines to simulate.

The chain is meant for the 2 MHz of the firmware, not for the 8 MHz that the lines up to
the first LED would carry. Every LED sends the clock on anew, and each link takes a little
off the length of its pulses. The last LED must still see pulses of 33 ns.

Data does not wear down like that. An LED takes each bit over with its clock and sends it on
with the next edge of it, so what one link does to a bit ends at the next LED. There it only
has to stand before the clock rises.

Assumed: how strong and how fast the outputs of an LED are, because no sheet of the SK9822
says it. An LED is also taken to pass a pulse on as long as it saw it.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from itertools import groupby, pairwise
from typing import TYPE_CHECKING

from pcb.harness import Endpoint
from pcb.harness.checks.pcbnew.net_routes import NetRoute, RoutedTrack
from pcb.harness.components.resistor import ResistorPin
from shared.dimensions import BOARD_SQUARES
from shared.electronics.sk9822 import Sk9822Pin

from ..nets import TERMINATED_TURNS, BoardNet, led_link, led_link_source
from ..power.spread import Spread
from .clock_edges import LED_INPUT, Driver, FastLine, track

if TYPE_CHECKING:
    from shared.hall_banks import SquarePosition

    from ..board import Board

# Assumed as a whole: from as strong as the buffer in front of the chain to half as strong.
LED_OUTPUT = Driver(volts=5.0, ohms=(15.0, 130.0), edge_seconds=(1e-9, 3e-9))
# The maker joins LEDs without resistors (SK9822-001 Rev B/1, page 10). How far such a line
# rings depends on the assumed output alone, so its peaks are not judged.
CHAINED_INPUT = replace(LED_INPUT, rating_volts=(-10.0, 10.0))

LINKS = tuple(pairwise(square.position for square in BOARD_SQUARES.led_chain))


def led_link_nets() -> tuple[BoardNet, ...]:
    """Every net between two LEDs, with those in front of a resistor."""
    return (
        *(net for link in LINKS for net in led_link(*link)),
        *(led_link_source(*turn) for turn in TERMINATED_TURNS),
    )


def led_links(board: Board, routes: Mapping[str, NetRoute]) -> dict[BoardNet, FastLine]:
    """Every link as it is routed, by the net that enters the next LED."""
    lines: dict[BoardNet, FastLine] = {}
    for source, receiver in LINKS:
        data, clock = led_link(source, receiver)
        lines[data] = _data_line(board, routes, source, receiver)
        way = routes[clock.label].way(
            _pin(board, source, Sk9822Pin.CLOCK_OUT),
            _pin(board, receiver, Sk9822Pin.CLOCK_IN),
        )
        lines[clock] = _line(way, Spread.exactly(0.0))
    return lines


def _data_line(
    board: Board,
    routes: Mapping[str, NetRoute],
    source: SquarePosition,
    receiver: SquarePosition,
) -> FastLine:
    """At a turn the few millimetres in front of the resistor count as behind it."""
    data, _ = led_link(source, receiver)
    start = _pin(board, source, Sk9822Pin.DATA_OUT)
    end = _pin(board, receiver, Sk9822Pin.DATA_IN)
    if (source, receiver) not in TERMINATED_TURNS:
        return _line(routes[data.label].way(start, end), Spread.exactly(0.0))
    resistor = board.led_turn_terminations[source.name]
    front = routes[led_link_source(source, receiver).label]
    way = (
        *front.way(start, resistor.endpoint(ResistorPin.TERMINAL_B)),
        *routes[data.label].way(resistor.endpoint(ResistorPin.TERMINAL_A), end),
    )
    tolerance = resistor.tolerance_percent / 100
    return _line(way, Spread.within(resistor.resistance_ohms, tolerance))


def _pin(board: Board, square: SquarePosition, pin: Sk9822Pin) -> Endpoint:
    return board.leds[square.name].endpoint(pin)


def _line(way: tuple[RoutedTrack, ...], series_ohms: Spread) -> FastLine:
    """Lengths are rounded to 0.1 mm, so that equal links give equal lines."""
    lines = tuple(
        track(round(sum(piece.length_mm for piece in pieces), 1), width_mm)
        for width_mm, pieces in groupby(way, key=lambda piece: piece.width_mm)
    )
    return FastLine(LED_OUTPUT, series_ohms, lines, CHAINED_INPUT)
