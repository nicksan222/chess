"""The connector of the off-board display module."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.placement import place_on_strip
from pcb.components.connectors.oled_connector_4_pin import OledConnector4Pin

if TYPE_CHECKING:
    from pcb.board.board import Board


def add_display(board: Board) -> None:
    place_on_strip(
        board,
        OledConnector4Pin,
        "J2",
        purpose="OLED harness header (module wired by its pad labels)",
        ground=BoardNet.GROUND,
        three_volts_three=BoardNet.THREE_VOLTS_THREE,
        i2c_clock=BoardNet.I2C_SCL,
        i2c_data=BoardNet.I2C_SDA,
        mounting_tab_a=BoardNet.GROUND,
        mounting_tab_b=BoardNet.GROUND,
    )
