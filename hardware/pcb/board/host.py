"""The Raspberry Pi socket, its pin map and the test points of its I2C bus."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.controls import BUTTON_HEADER_CONNECTIONS
from pcb.board.nets import UNUSED, BoardNet
from pcb.board.placement import board_placement, place_on_strip
from pcb.components.connectors.host_gpio_socket_40_pin import HostGpioSocket40Pin
from pcb.components.connectors.test_point import TestPoint
from pcb.harness import Side
from shared import dimensions
from shared.electronics.raspberry_pi_header import RaspberryPiHeaderPin

if TYPE_CHECKING:
    from pcb.board.board import Board

# Header pins the chessboard uses; every other pin is explicitly unused.
HEADER_CONNECTIONS = {
    RaspberryPiHeaderPin.THREE_VOLTS_THREE: BoardNet.THREE_VOLTS_THREE,
    RaspberryPiHeaderPin.FIVE_VOLTS: BoardNet.FIVE_VOLTS,
    RaspberryPiHeaderPin.I2C_SDA: BoardNet.I2C_SDA,
    RaspberryPiHeaderPin.FIVE_VOLTS_ALT: BoardNet.FIVE_VOLTS,
    RaspberryPiHeaderPin.I2C_SCL: BoardNet.I2C_SCL,
    RaspberryPiHeaderPin.GROUND_6: BoardNet.GROUND,
    RaspberryPiHeaderPin.GROUND_9: BoardNet.GROUND,
    RaspberryPiHeaderPin.GROUND_14: BoardNet.GROUND,
    RaspberryPiHeaderPin.THREE_VOLTS_THREE_ALT: BoardNet.THREE_VOLTS_THREE,
    RaspberryPiHeaderPin.SPI_DATA_GPIO10: BoardNet.SPI_DATA_3V3,
    RaspberryPiHeaderPin.GROUND_20: BoardNet.GROUND,
    RaspberryPiHeaderPin.SPI_CLOCK_GPIO11: BoardNet.SPI_CLK_3V3,
    RaspberryPiHeaderPin.GROUND_25: BoardNet.GROUND,
    RaspberryPiHeaderPin.GROUND_30: BoardNet.GROUND,
    RaspberryPiHeaderPin.GROUND_34: BoardNet.GROUND,
    RaspberryPiHeaderPin.LED_EN_GPIO26: BoardNet.LED_EN,
    RaspberryPiHeaderPin.GROUND_39: BoardNet.GROUND,
    **BUTTON_HEADER_CONNECTIONS,
}


def add_host(board: Board) -> None:
    board.host_header = board.place(
        HostGpioSocket40Pin,
        reference="J1",
        placement=board_placement(
            *dimensions.PI_HEADER_CENTER_MM,
            (dimensions.PI_ROTATION_DEG + 90) % 360,
            Side.BOTTOM,
        ),
        purpose="Raspberry Pi Zero 2 W GPIO socket",
        **{
            pin.name.lower(): HEADER_CONNECTIONS.get(pin, UNUSED)
            for pin in RaspberryPiHeaderPin
        },
    )
    place_on_strip(
        board,
        TestPoint,
        "TP6",
        purpose="I2C clock test point",
        probe=BoardNet.I2C_SCL,
    )
    place_on_strip(
        board,
        TestPoint,
        "TP7",
        purpose="I2C data test point",
        probe=BoardNet.I2C_SDA,
    )
