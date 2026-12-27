"""Routes of the shared I2C bus and of the Hall sensor outputs."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.placement import board_point
from pcb.board.stackup import INNER_SIGNALS, SIGNALS
from pcb.harness import NetRoute
from shared import dimensions
from shared.electronics.hall_sensor import HallSensorPin
from shared.hall_banks import BANK_COLUMNS, BANK_ROWS, HallBank

if TYPE_CHECKING:
    from pcb.board.board import Board

# Keep each sense route this far inside the border of its bank.
BANK_MARGIN_MM = 1


def bus_routes() -> tuple[NetRoute, ...]:
    """Reserve the expanders' escape vias before longer routes can occupy them."""
    return tuple(
        NetRoute(
            net,
            layers=INNER_SIGNALS,
            preferred_layer=layer,
            priority=2,
            reserve_group=True,
        )
        for net, layer in zip(
            (BoardNet.I2C_SDA, BoardNet.I2C_SCL), INNER_SIGNALS, strict=True
        )
    )


def sense_routes(board: Board) -> tuple[NetRoute, ...]:
    """Connect each sensor to its expander without leaving their bank."""
    return tuple(
        NetRoute(
            board.sensors[square.name].net(HallSensorPin.ACTIVE_LOW_OUTPUT),
            layers=SIGNALS,
            area=_bank_area(bank),
            diagonals=True,
            prune_unused_vias=True,
            priority=3,
        )
        for bank in dimensions.HALL_BANKS
        for square in bank.members
    )


def _bank_area(bank: HallBank) -> tuple[float, float, float, float]:
    centre = board_point(
        *bank.centre(dimensions.SQUARE_SIZE_MM, dimensions.PLAYING_SPAN_MM)
    )
    half_width = BANK_COLUMNS * dimensions.SQUARE_SIZE_MM / 2 - BANK_MARGIN_MM
    half_height = BANK_ROWS * dimensions.SQUARE_SIZE_MM / 2 - BANK_MARGIN_MM
    return (
        centre.x_mm - half_width,
        centre.y_mm - half_height,
        centre.x_mm + half_width,
        centre.y_mm + half_height,
    )
