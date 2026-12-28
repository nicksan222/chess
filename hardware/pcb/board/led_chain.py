"""Sixty-four clocked LEDs in one serpentine chain, with their local parts."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import TERMINATED_TURNS, BoardNet, led_link, led_link_source
from pcb.board.placement import board_placement
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.components.leds.clocked_rgb_led import ClockedRgbLed
from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
from pcb.harness import NoConnect
from shared import dimensions

if TYPE_CHECKING:
    from pcb.board.board import Board
    from shared.hall_banks import SquarePosition
    from shared.squares import BoardSquare

FIRST_LED_NUMBER = 6
FIRST_LED_BYPASS_NUMBER = 8
TURN_RESISTOR_REFERENCES = ("R10", "R11", "R12")

# Placement offsets from the LED centre, in millimetres.
LED_BYPASS_OFFSET_MM = 4
# The DATA_OUT land is 2.6 mm outward and 1.6 mm down; the termination centre is
# another 3.05 mm outward.
TURN_TERMINATION_OUTWARD_MM = 5.65
TURN_TERMINATION_DOWN_MM = 1.6


def add_led_chain(board: Board) -> None:
    chain = dimensions.BOARD_SQUARES.led_chain
    board.leds = {square.name: _place_led(board, square) for square in chain}
    board.led_bypasses = {square.name: _place_bypass(board, square) for square in chain}
    board.led_turn_terminations = {
        source.name: _place_turn_resistor(board, source, receiver, reference)
        for (source, receiver), reference in zip(
            TERMINATED_TURNS, TURN_RESISTOR_REFERENCES, strict=True
        )
    }


def _chain_runs_right(square: BoardSquare) -> bool:
    """The chain crosses its first row to the right, the next one back, and so on."""
    row = square.led_chain_index // dimensions.GRID_COUNT
    return row % 2 == 0


def _rotation_degrees(square: BoardSquare) -> float:
    """Face each LED's outputs along the chain; unturned, they are on the left."""
    return 180 if _chain_runs_right(square) else 0


def _inputs(square: BoardSquare) -> tuple[BoardNet, BoardNet]:
    """Data and clock from the strip for the first LED, else from the LED before."""
    if square.led_chain_index == 0:
        return BoardNet.LED_DATA_5V, BoardNet.LED_CLK_5V
    source = dimensions.BOARD_SQUARES.led_chain[square.led_chain_index - 1]
    return led_link(source.position, square.position)


def _outputs(square: BoardSquare) -> tuple[BoardNet | NoConnect, BoardNet | NoConnect]:
    """Data and clock to the next LED; a terminated turn starts at its resistor."""
    chain = dimensions.BOARD_SQUARES.led_chain
    if square == chain[-1]:
        return (
            NoConnect("Last LED has no downstream data receiver"),
            NoConnect("Last LED has no downstream clock receiver"),
        )
    link = square.position, chain[square.led_chain_index + 1].position
    data, clock = led_link(*link)
    if link in TERMINATED_TURNS:
        data = led_link_source(*link)
    return data, clock


def _place_led(board: Board, square: BoardSquare) -> ClockedRgbLed:
    data_in, clock_in = _inputs(square)
    data_out, clock_out = _outputs(square)
    return board.place(
        ClockedRgbLed,
        reference=f"U{FIRST_LED_NUMBER + square.led_chain_index}",
        placement=board_placement(*square.led_position_mm, _rotation_degrees(square)),
        purpose=f"LED of square {square.name}",
        data_in=data_in,
        clock_in=clock_in,
        ground=BoardNet.GROUND,
        five_volts=BoardNet.LED_5V,
        data_out=data_out,
        clock_out=clock_out,
    )


def _place_bypass(board: Board, square: BoardSquare) -> Capacitor100Nanofarad:
    """Beside the LED's supply pads, which are above it when it is not turned."""
    x, y = square.led_position_mm
    up = -LED_BYPASS_OFFSET_MM if _chain_runs_right(square) else LED_BYPASS_OFFSET_MM
    return board.place(
        Capacitor100Nanofarad,
        reference=f"C{FIRST_LED_BYPASS_NUMBER + square.led_chain_index}",
        placement=board_placement(x, y + up, _rotation_degrees(square)),
        purpose=f"Supply bypass of the LED of {square.name}",
        terminal_a=BoardNet.LED_5V,
        terminal_b=BoardNet.GROUND,
    )


def _place_turn_resistor(
    board: Board, source: SquarePosition, receiver: SquarePosition, reference: str
) -> Resistor56Ohm:
    """Beside the data output of the unturned LED at the left end of its row."""
    x, y = dimensions.BOARD_SQUARES.by_position(source).led_position_mm
    data, _ = led_link(source, receiver)
    return board.place(
        Resistor56Ohm,
        reference=reference,
        placement=board_placement(
            x - TURN_TERMINATION_OUTWARD_MM, y - TURN_TERMINATION_DOWN_MM
        ),
        purpose="Series resistor of the LED data at a turn of the chain",
        terminal_a=data,
        terminal_b=led_link_source(source, receiver),
    )
