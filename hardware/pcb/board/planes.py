"""Copper areas of the supplies: four inner planes, one of them split, and five pours.

Corners are those of the shared contract, from the centre of the playing area.
"""

from __future__ import annotations

from pcb.board.nets import BoardNet
from pcb.board.placement import board_point
from pcb.board.shop_limits import INSIDE_TRACK
from pcb.harness import CopperLayer
from pcb.harness.base.pcbnew.layout import Plane
from shared import dimensions

# Copper of two nets on one plane layer keeps this gap, like tracks of the board.
PLANE_GAP_MM = 0.30
PLANE_INSET_MM = 1.0
# As narrow as a track of the strip. The planes run between the pins of the Pi's header on
# webs of 0.24 mm, and KiCad's own least width of 0.25 mm would cut every one of them.
PLANE_LEAST_WIDTH_MM = INSIDE_TRACK.board_mm
# In2 changes its net here, between the strip and the first row of sensors.
SPLIT_Y_MM = -145.0
SPLIT_GAP_MM = 0.5


# --- Pours of the strip on the outer sides -----------------------------------
# From the contacts of the USB-C socket to the vias on both sides of the surge clamp.
VBUS_BELOW = (
    (-80.2, -232.0),
    (-71.4, -232.0),
    (-71.4, -229.4),
    (-75.4, -224.2),
    (-80.2, -224.2),
)
# Round the surge clamp to both ends of the eFuse's input, past the input capacitors. The
# notch leaves the settings of the eFuse their vias.
VBUS_ON_TOP = (
    (-80.0, -230.6),
    (-75.2, -230.6),
    (-75.2, -222.9),
    (-78.9, -222.9),
    (-78.9, -218.5),
    (-75.5, -218.5),
    (-75.5, -217.65),
    (-84.3, -217.65),
    (-84.3, -227.0),
    (-80.0, -227.0),
)
# From the eFuse's output to its three capacitors.
FIVE_VOLTS_ON_TOP = (
    (-71.2, -221.0),
    (-63.2, -221.0),
    (-63.2, -217.65),
    (-71.2, -217.65),
)
# The way of the Pi's current round the openings, in the empty space behind them and beside
# the Pi. It takes a part of that current off the plane below.
FIVE_VOLTS_TO_THE_PI = (
    (-94.0, -146.0),
    (-94.0, -162.0),
    (107.0, -162.0),
    (107.0, -202.0),
    (138.0, -202.0),
    (138.0, -146.0),
)
# From the LED switch and its two capacitors over the split to the plane under the squares.
LED_5V_ON_TOP = (
    (-109.0, -168.4),
    (-102.2, -168.4),
    (-102.2, -171.4),
    (-98.3, -171.4),
    (-98.3, -183.0),
    (-96.6, -183.0),
    (-96.6, -145.2),
    (-103.0, -145.2),
    (-103.0, -142.2),
    (-109.0, -142.2),
)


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
        minimum_width_mm=PLANE_LEAST_WIDTH_MM,
        polygon=tuple(board_point(*corner) for corner in corners),
        priority=priority,
    )


def _whole_layer(net: BoardNet, layer: CopperLayer) -> Plane[BoardNet]:
    return Plane(
        net,
        layer,
        inset_mm=PLANE_INSET_MM,
        clearance_mm=PLANE_GAP_MM,
        minimum_width_mm=PLANE_LEAST_WIDTH_MM,
    )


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
        _pour(BoardNet.VBUS, CopperLayer.BOTTOM, *VBUS_BELOW),
        _pour(BoardNet.VBUS, CopperLayer.TOP, *VBUS_ON_TOP),
        _pour(BoardNet.FIVE_VOLTS, CopperLayer.TOP, *FIVE_VOLTS_ON_TOP),
        _pour(BoardNet.FIVE_VOLTS, CopperLayer.TOP, *FIVE_VOLTS_TO_THE_PI),
        _pour(BoardNet.LED_5V, CopperLayer.TOP, *LED_5V_ON_TOP),
    )
