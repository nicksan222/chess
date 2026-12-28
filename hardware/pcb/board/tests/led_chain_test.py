"""The chain runs back and forth from H1 to A1, each LED facing on."""

from itertools import pairwise
from math import dist

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import OPEN, nets_of, pins_on, rewire, square_under
from pcb.harness.components.capacitor import CapacitorPin
from shared.electronics.sk9822 import Sk9822Pin as Pin

BOARD = Board()

# From the strip upwards, one line for each row of the board: the squares as the chain
# passes them, then how far every LED of that row is turned. The outputs of an unturned
# LED are on its left. Seen from above, H1 is the corner at the lower left.
ROWS = """
H1 H2 H3 H4 H5 H6 H7 H8  180
G8 G7 G6 G5 G4 G3 G2 G1    0
F1 F2 F3 F4 F5 F6 F7 F8  180
E8 E7 E6 E5 E4 E3 E2 E1    0
D1 D2 D3 D4 D5 D6 D7 D8  180
C8 C7 C6 C5 C4 C3 C2 C1    0
B1 B2 B3 B4 B5 B6 B7 B8  180
A8 A7 A6 A5 A4 A3 A2 A1    0
"""
DEGREES = {
    square: float(degrees)
    for *squares, degrees in map(str.split, ROWS.strip().splitlines())
    for square in squares
}
CHAIN = list(DEGREES)
# Three turns have a resistor in the data line, from its second end to its first.
TURN_RESISTORS = {"R10": "G1_TO_F1", "R11": "E1_TO_D1", "R12": "C1_TO_B1"}


def squares_passed(
    board: Board, first: BoardNet, input_pin: Pin, output_pin: Pin
) -> list[str]:
    """Follow one line of the chain from pin to pin, whatever its nets are called."""
    behind_resistor = {
        nets_of(board, reference)["2"]: nets_of(board, reference)["1"]
        for reference in TURN_RESISTORS
    }
    squares: list[str] = []
    net = first.label
    while net != OPEN:
        pins = pins_on(board, BoardNet(behind_resistor.get(net, net)))
        led = next(
            led for led in board.leds.values() if f"{led.reference}.{input_pin}" in pins
        )
        square = square_under(led.pin_position(Pin.CLOCK_IN))
        if square in squares:
            raise ValueError(f"the chain returns to {square}")
        squares.append(square)
        net = nets_of(board, led.reference)[output_pin]
    return squares


@pytest.mark.parametrize(
    ("first", "input_pin", "output_pin"),
    [
        (BoardNet.LED_DATA_5V, Pin.DATA_IN, Pin.DATA_OUT),
        (BoardNet.LED_CLK_5V, Pin.CLOCK_IN, Pin.CLOCK_OUT),
    ],
    ids=["data", "clock"],
)
def test_the_chain_passes_all_squares_in_order(
    first: BoardNet, input_pin: Pin, output_pin: Pin
) -> None:
    assert len(CHAIN) == 64
    assert squares_passed(BOARD, first, input_pin, output_pin) == CHAIN


def test_a_chain_without_an_end_is_found() -> None:
    board = Board()
    rewire(board.leds["A1"], {Pin.DATA_OUT: BoardNet.LED_DATA_5V})
    with pytest.raises(ValueError, match="the chain returns to H1"):
        squares_passed(board, BoardNet.LED_DATA_5V, Pin.DATA_IN, Pin.DATA_OUT)


def test_references_count_along_the_chain() -> None:
    assert {name: led.reference for name, led in BOARD.leds.items()} == {
        square: f"U{number}" for number, square in enumerate(CHAIN, start=6)
    }


def test_every_led_is_turned_by_its_row_and_not_by_its_rank() -> None:
    turned = {name: led.placement.rotation_degrees for name, led in BOARD.leds.items()}
    assert turned == DEGREES


def test_outputs_face_the_next_led_in_the_row() -> None:
    row_links = 0
    for source, receiver in pairwise(BOARD.leds.values()):
        if source.placement.y_mm != receiver.placement.y_mm:
            continue
        row_links += 1
        for output, input_pin in (
            (Pin.DATA_OUT, Pin.DATA_IN),
            (Pin.CLOCK_OUT, Pin.CLOCK_IN),
        ):
            gap_mm = abs(
                source.pin_position(output).x_mm - receiver.pin_position(input_pin).x_mm
            )
            pitch_mm = abs(source.placement.x_mm - receiver.placement.x_mm)
            assert gap_mm < pitch_mm, f"{source.reference} is turned the wrong way"
    assert row_links == 56


def test_only_the_turns_at_the_left_edge_have_a_resistor() -> None:
    for reference, turn in TURN_RESISTORS.items():
        assert nets_of(BOARD, reference) == {
            "1": f"LED_DATA_{turn}",
            "2": f"LED_DATA_{turn}_SRC",
        }
    assert list(BOARD.led_turn_terminations) == ["G1", "E1", "C1"]


def test_turn_resistors_sit_outside_the_leds_that_they_serve() -> None:
    leftmost = min(led.placement.x_mm for led in BOARD.leds.values())
    rows = sorted({led.placement.y_mm for led in BOARD.leds.values()})
    served_rows: list[int] = []
    for square, resistor in BOARD.led_turn_terminations.items():
        led = BOARD.leds[square]
        assert led.placement.x_mm == leftmost
        assert resistor.placement.x_mm < leftmost
        served_rows.append(rows.index(led.placement.y_mm) + 1)
    assert served_rows == [2, 4, 6], "rows count from the strip"


def test_every_led_has_its_capacitor_beside_its_supply_pin() -> None:
    for square, led in BOARD.leds.items():
        capacitor = BOARD.led_bypasses[square]
        supply = led.pin_position(Pin.FIVE_VOLTS)
        terminal = capacitor.pin_position(CapacitorPin.TERMINAL_A)
        gap_mm = dist((supply.x_mm, supply.y_mm), (terminal.x_mm, terminal.y_mm))
        assert gap_mm < 3.5, f"{capacitor.reference} is too far from {led.reference}"
        assert nets_of(BOARD, capacitor.reference) == {"1": "LED_5V", "2": "GND"}
        # Chosen: the sheet of the LED asks for a capacitor at each one but gives no value.
        assert capacitor.capacitance_farads >= 100e-9
