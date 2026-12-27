"""The panel buttons: their switches, header pins and printed names."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.placement import board_placement, board_point
from pcb.components.switches.tactile_button import TactileButton
from pcb.harness.base.pcbnew.layout import Label
from shared import dimensions
from shared.panel_buttons import PANEL_BUTTONS

if TYPE_CHECKING:
    from pcb.board.board import Board

BUTTON_HEADER_CONNECTIONS = {
    button.header_pin: BoardNet(button.net_name) for button in PANEL_BUTTONS
}


def add_controls(board: Board) -> None:
    board.buttons = {
        button.name: board.place(
            TactileButton,
            reference=button.switch_reference,
            placement=board_placement(*button.position_mm),
            purpose="Momentary panel button, 8.0 mm round stem",
            signal=BoardNet(button.net_name),
            ground=BoardNet.GROUND,
        )
        for button in PANEL_BUTTONS
    }


def button_labels() -> tuple[Label, ...]:
    """Name each button on the side that faces away from the middle of the strip."""
    return tuple(
        Label(
            button.name,
            board_point(
                button.x_mm,
                button.y_mm
                + (4.5 if button.y_mm > dimensions.PANEL_ORIGIN_Y_MM else -4.5),
            ),
            0.9,
        )
        for button in PANEL_BUTTONS
    )
