"""The pages of the schematic: one subject each, so that a fault leads to one page.

The parts of the strip go by the module that places them. Those of the squares go by the
row of the LED chain and by the expander that reads the sensors, because a broken link
darkens the rest of a chain and a broken expander silences its eight squares.
"""

from __future__ import annotations

from itertools import batched
from typing import TYPE_CHECKING

from pcb.harness import SchematicSheet
from shared import dimensions

if TYPE_CHECKING:
    from pcb.board.board import Board


def led_sheets(board: Board) -> tuple[SchematicSheet, ...]:
    """One page for each row of the chain, in the order in which data runs."""
    return tuple(
        SchematicSheet(
            f"LEDs {row[0].name} to {row[-1].name}",
            tuple(
                parts[square.name].reference
                for parts in (
                    board.leds,
                    board.led_bypasses,
                    board.led_turn_terminations,
                )
                for square in row
                if square.name in parts
            ),
        )
        for row in batched(dimensions.BOARD_SQUARES.led_chain, dimensions.GRID_COUNT)
    )


def sensor_sheets(board: Board) -> tuple[SchematicSheet, ...]:
    """One page for each expander with the sensors on its inputs, from P0 to P7."""
    return tuple(
        SchematicSheet(
            f"Hall sensors {names[0]} to {names[-1]}, expander at 0x{bank.address:02X}",
            (
                board.sensor_banks[bank.label].reference,
                board.bank_bypasses[bank.label].reference,
                *(board.sensors[name].reference for name in names),
                *(board.sensor_bypasses[name].reference for name in names),
            ),
        )
        for bank in dimensions.HALL_BANKS
        for names in (tuple(square.name for square in bank.members),)
    )
