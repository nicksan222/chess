"""Host signals and LED control nets that stay on the strip."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.stackup import OUTER_SIGNALS, SIGNALS
from pcb.harness import CopperPath, NetRoute
from pcb.harness.components.resistor import ResistorPin
from shared.electronics.ahct125 import Ahct125Pin

if TYPE_CHECKING:
    from pcb.board.board import Board


def strip_paths(board: Board) -> tuple[CopperPath, ...]:
    """Join the LED data buffer to its series resistor directly."""
    termination = board.led_data_termination
    return (
        CopperPath(
            termination.net(ResistorPin.TERMINAL_B),
            (
                termination.endpoint(ResistorPin.TERMINAL_B),
                board.led_buffer.endpoint(Ahct125Pin.BUFFER_1_OUTPUT),
            ),
        ),
    )


def strip_routes() -> tuple[NetRoute, ...]:
    return tuple(
        NetRoute(net, layers=layers, prune_unused_vias=True, reserve_group=True)
        for net, layers in (
            (BoardNet.LED_CLK_5V, OUTER_SIGNALS),
            (BoardNet.LED_DATA_5V, OUTER_SIGNALS),
            (BoardNet.LED_EN, SIGNALS),
            (BoardNet.LED_EN_GATE, OUTER_SIGNALS),
            (BoardNet.LED_EN_N, OUTER_SIGNALS),
            (BoardNet.LED_OE_N, SIGNALS),
            (BoardNet.LED_SW_GATE, OUTER_SIGNALS),
            (BoardNet.SPI_CLK_3V3, OUTER_SIGNALS),
            (BoardNet.SPI_DATA_3V3, OUTER_SIGNALS),
        )
    )
