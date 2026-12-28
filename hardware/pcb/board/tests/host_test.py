"""The Pi's socket and the console carry the nets that `docs/host.md` lists."""

import re

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import nets_of, pins_on
from pcb.harness import NoConnect
from shared.electronics.references import ComponentReference

BOARD = Board()

# Odd pins on the left and even ones on the right, as on the header itself.
HEADER = """
 1 +3V3           2 +5V
 3 I2C_SDA        4 +5V
 5 I2C_SCL        6 GND
 7 TOUCH_INT_N    8 UART_TX
 9 GND           10 UART_RX
11 TOUCH_RST_N   12 open
13 LCD_RST_N     14 GND
15 open          16 TOUCH_SDA
17 +3V3          18 TOUCH_SCL
19 LCD_MOSI      20 GND
21 LCD_MISO      22 LCD_DC
23 LCD_SCLK      24 LCD_CS_N
25 GND           26 open
27 open          28 open
29 open          30 GND
31 open          32 open
33 LCD_BL_PWM    34 GND
35 open          36 LED_FAULT_N
37 LED_EN        38 LED_DATA
39 GND           40 LED_CLK
"""


def open_pin_reasons() -> dict[int, str]:
    return {
        int(endpoint.pin): connection.reason
        for endpoint, connection in BOARD.host_header.pin_connections()
        if isinstance(connection, NoConnect)
    }


def test_every_header_pin_has_its_net() -> None:
    expected = dict(re.findall(r"(\d+) (\S+)", HEADER))
    assert len(expected) == 40
    assert nets_of(BOARD, "J1") == expected


@pytest.mark.parametrize(
    ("pins", "reason"),
    [
        ((27, 28), "EEPROM"),
        ((12, 35), "SPI1"),
        ((15, 26, 29, 31, 32), "Spare"),
    ],
)
def test_each_open_pin_says_why(pins: tuple[int, ...], reason: str) -> None:
    reasons = open_pin_reasons()
    assert {pin for pin, text in reasons.items() if reason in text} == set(pins)


def test_no_open_pin_is_left_without_a_kind() -> None:
    assert set(open_pin_reasons()) == {12, 15, 26, 27, 28, 29, 31, 32, 35}


def test_the_console_pads_are_ground_transmit_and_receive() -> None:
    assert nets_of(BOARD, "J8") == {"1": "GND", "2": "UART_TX", "3": "UART_RX_R"}
    # From the middle of the playing area: x 70, 72.54 and 75.08 at y -167, seen from above.
    pads = BOARD.strip_parts[ComponentReference.UART_PADS]
    places = [pads.pin_position(pin) for pin in pads.definition.pin_type]
    assert [round(place.x_mm, 2) for place in places] == [70, 72.54, 75.08]


def test_the_console_reaches_the_pi_only_through_its_resistor() -> None:
    assert pins_on(BOARD, BoardNet.UART_RX) == {"J1.10", "R34.2"}
    assert pins_on(BOARD, BoardNet.UART_RX_R) == {"J8.3", "R34.1"}
    assert pins_on(BOARD, BoardNet.UART_TX) == {"J1.8", "J8.2"}


def test_the_sensor_bus_has_no_resistor_of_its_own() -> None:
    """The Pi has 1.8 kohm on these two pins; more on the board would only load them."""
    expanders = ("U1", "U2", "U3", "U4", "U70", "U71", "U72", "U73")
    assert pins_on(BOARD, BoardNet.I2C_SCL) == {
        "J1.5",
        *(f"{reference}.14" for reference in expanders),
    }
    assert pins_on(BOARD, BoardNet.I2C_SDA) == {
        "J1.3",
        *(f"{reference}.15" for reference in expanders),
    }
