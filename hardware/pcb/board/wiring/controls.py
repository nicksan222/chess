"""Routes from the panel buttons to the host header."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.stackup import INNER_SIGNALS
from pcb.harness import CopperLayer, NetRoute, PinLaunch
from shared.panel_buttons import PANEL_BUTTONS

if TYPE_CHECKING:
    from pcb.board.board import Board


def button_routes(board: Board) -> tuple[NetRoute, ...]:
    """Alternate the outer faces, so that neighbouring buttons do not compete."""
    return tuple(
        NetRoute(
            BoardNet(button.net_name),
            preferred_layer=CopperLayer.BOTTOM if index % 2 == 0 else CopperLayer.TOP,
            priority=1,
            launch=PinLaunch(
                board.host_header.reference,
                fallback_layers=tuple(
                    INNER_SIGNALS[
                        (button.fallback_layer_index + offset) % len(INNER_SIGNALS)
                    ]
                    for offset in range(len(INNER_SIGNALS))
                ),
                x_offset_mm=button.header_launch_x_offset_mm,
            ),
        )
        for index, button in enumerate(PANEL_BUTTONS.routing_order)
    )
