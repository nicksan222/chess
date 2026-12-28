"""The Raspberry Pi socket with its pin map, and the pads of the serial console."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.placement import place_on_strip
from pcb.components.connectors.host_gpio_socket_40_pin import HostGpioSocket40Pin
from pcb.components.connectors.uart_pads_3_pin import UartPads3Pin
from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
from pcb.harness import NoConnect
from shared.electronics.raspberry_pi_header import RaspberryPiHeaderPin
from shared.electronics.references import ComponentReference as Ref
from shared.wiring import HEADER_NETS, ID_EEPROM_GPIO, SPI1_CLAIMED_GPIO

if TYPE_CHECKING:
    from pcb.board.board import Board

EEPROM_PIN = NoConnect("Never connect: at boot the Pi looks for an EEPROM here")
CLAIMED_PIN = NoConnect("The Pi's driver of the LED bus, SPI1, claims this pin")
SPARE_PIN = NoConnect("Spare pin of the Pi")


def add_host(board: Board) -> None:
    board.host_header = place_on_strip(
        board,
        HostGpioSocket40Pin,
        Ref.HOST_GPIO_HEADER,
        purpose="Socket of the Raspberry Pi under the board",
        **{pin.name.lower(): _connection(pin) for pin in RaspberryPiHeaderPin},
    )
    place_on_strip(
        board,
        UartPads3Pin,
        Ref.UART_PADS,
        purpose="Serial console of the Pi",
        ground=BoardNet.GROUND,
        pi_transmit=BoardNet.UART_TX,
        pi_receive=BoardNet.UART_RX_R,
    )
    # A serial adapter holds its output high, also while the Pi has no supply.
    place_on_strip(
        board,
        Resistor1Kilohm,
        Ref.CONSOLE_RECEIVE_SERIES,
        purpose="Limits the current from a serial adapter into the Pi",
        terminal_a=BoardNet.UART_RX_R,
        terminal_b=BoardNet.UART_RX,
    )


def _connection(pin: RaspberryPiHeaderPin) -> BoardNet | NoConnect:
    """The net of a pin in the shared contract, or the reason why it stays open."""
    net = HEADER_NETS[pin]
    if net is not None:
        return BoardNet(net)
    if pin.gpio in ID_EEPROM_GPIO:
        return EEPROM_PIN
    return CLAIMED_PIN if pin.gpio in SPI1_CLAIMED_GPIO else SPARE_PIN
