"""Copper areas of the supplies: four inner planes, one of them split.

Corners are those of the shared contract, from the centre of the playing area.
"""

from __future__ import annotations

from pcb.board.nets import BoardNet
from pcb.board.placement import board_point
from pcb.harness import CopperLayer
from pcb.harness.base.pcbnew.layout import Plane
from shared import dimensions

# Copper of two nets on one plane layer keeps this gap, like tracks of the board.
PLANE_GAP_MM = 0.30
PLANE_INSET_MM = 1.0
# In2 changes its net here, between the strip and the first row of sensors.
SPLIT_Y_MM = -145.0
SPLIT_GAP_MM = 0.5


def _pour(
    net: BoardNet,
    layer: CopperLayer,
    *corners: tuple[float, float],
    priority: int = 0,
) -> Plane[BoardNet]:
    return Plane(
        net,
        layer,
        clearance_mm=PLANE_GAP_MM,
        polygon=tuple(board_point(*corner) for corner in corners),
        priority=priority,
    )


def _whole_layer(net: BoardNet, layer: CopperLayer) -> Plane[BoardNet]:
    return Plane(net, layer, inset_mm=PLANE_INSET_MM, clearance_mm=PLANE_GAP_MM)


def _across_the_board(
    net: BoardNet, layer: CopperLayer, front_y_mm: float, rear_y_mm: float
) -> Plane[BoardNet]:
    board = dimensions.PCB_OUTLINE_MM
    west, east = board.x0 + PLANE_INSET_MM, board.x1 - PLANE_INSET_MM
    return _pour(
        net,
        layer,
        (west, front_y_mm),
        (east, front_y_mm),
        (east, rear_y_mm),
        (west, rear_y_mm),
    )


def board_planes() -> tuple[Plane[BoardNet], ...]:
    board = dimensions.PCB_OUTLINE_MM
    return (
        _whole_layer(BoardNet.GROUND, CopperLayer.INNER_1),
        _across_the_board(
            BoardNet.FIVE_VOLTS,
            CopperLayer.INNER_2,
            board.y0 + PLANE_INSET_MM,
            SPLIT_Y_MM - SPLIT_GAP_MM / 2,
        ),
        _across_the_board(
            BoardNet.LED_5V,
            CopperLayer.INNER_2,
            SPLIT_Y_MM + SPLIT_GAP_MM / 2,
            board.y1 - PLANE_INSET_MM,
        ),
        _whole_layer(BoardNet.THREE_VOLTS_THREE, CopperLayer.INNER_3),
        _whole_layer(BoardNet.GROUND, CopperLayer.INNER_4),
    )
