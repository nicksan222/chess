"""The LED switch and the LED buffer are joined pin by pin as listed here.

Pinouts: U76 from TI SLVS841G, U5 from TI SCLS264R. Of a resistor, pin 1 is the end of the
first net named in the description of its part.
"""

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import OPEN, nets_of, pins_on

BOARD = Board()

NODES = {
    BoardNet.LED_EN: "J1.37 R13.1",
    BoardNet.LED_SWITCH_EN: "R13.2 R14.1 U76.3",
    BoardNet.LED_FAULT_N: "J1.36 R23.2 U76.4",
    BoardNet.LED_SWITCH_ILIM: "U76.5 R22.1",
    # Data and clock: 33 ohm at the Pi, 1 kohm at the buffer, 56 ohm behind it, the first LED.
    BoardNet.LED_DATA: "J1.38 R29.1",
    BoardNet.LED_DATA_R: "R29.2 R38.1",
    BoardNet.LED_DATA_IN: "R38.2 U5.2",
    BoardNet.LED_DATA_BUF: "U5.3 R9.1",
    BoardNet.LED_DATA_5V: "R9.2 R17.1 U6.1",
    BoardNet.LED_CLK: "J1.40 R28.1",
    BoardNet.LED_CLK_R: "R28.2 R37.1",
    BoardNet.LED_CLK_IN: "R37.2 U5.5",
    BoardNet.LED_CLK_BUF: "U5.6 R25.1",
    BoardNet.LED_CLK_5V: "R25.2 R18.1 U6.2",
}


@pytest.mark.parametrize("net", NODES)
def test_each_node_joins_exactly_these_pins(net: BoardNet) -> None:
    assert pins_on(BOARD, net) == set(NODES[net].split())


def test_the_switched_rail_feeds_the_leds_the_buffer_and_their_capacitors() -> None:
    leds = {f"U{number}.4" for number in range(6, 70)}
    led_capacitors = {f"C{number}.1" for number in range(8, 72)}
    # Pins 10 and 13 switch the two unused channels of the buffer off.
    strip = {"U76.6", "C150.1", "C140.1", "C7.1", "U5.14", "U5.10", "U5.13", "TP14.1"}
    assert pins_on(BOARD, BoardNet.LED_5V) == leds | led_capacitors | strip


def test_the_buffer_enables_only_its_two_used_channels() -> None:
    pins = nets_of(BOARD, "U5")
    used_enables, unused_inputs = (pins["1"], pins["4"]), (pins["9"], pins["12"])
    assert used_enables == ("GND", "GND")
    assert unused_inputs == ("GND", "GND")
    assert {pin for pin, net in pins.items() if net == OPEN} == {"8", "11"}


def test_every_other_end_goes_to_ground() -> None:
    grounded = "U76.2 C149.2 C150.2 C140.2 R14.2 R22.2 U5.7 C7.2 R17.2 R18.2"
    assert set(grounded.split()) <= pins_on(BOARD, BoardNet.GROUND)


def test_the_fault_line_is_pulled_up_to_the_supply_of_the_pi() -> None:
    assert nets_of(BOARD, "R23") == {"1": "+3V3", "2": "LED_FAULT_N"}
