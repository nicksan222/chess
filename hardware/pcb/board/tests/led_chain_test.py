"""Each LED faces along the chain, whatever name its square has."""

from itertools import pairwise

from pcb.board.board import Board
from shared.electronics import Sk9822Pin


def test_outputs_face_the_next_led_in_the_row() -> None:
    row_links = 0
    for source, receiver in pairwise(Board().leds.values()):
        if source.placement.y_mm != receiver.placement.y_mm:
            continue
        row_links += 1
        for output, input_pin in (
            (Sk9822Pin.DATA_OUT, Sk9822Pin.DATA_IN),
            (Sk9822Pin.CLOCK_OUT, Sk9822Pin.CLOCK_IN),
        ):
            gap_mm = abs(
                source.pin_position(output).x_mm - receiver.pin_position(input_pin).x_mm
            )
            pitch_mm = abs(source.placement.x_mm - receiver.placement.x_mm)
            assert gap_mm < pitch_mm, f"{source.reference} is turned the wrong way"
    assert row_links == 56


def test_turn_resistors_sit_outside_the_leds_that_they_serve() -> None:
    board = Board()
    leftmost = min(led.placement.x_mm for led in board.leds.values())
    rows = sorted({led.placement.y_mm for led in board.leds.values()})
    served_rows: list[int] = []
    for square, resistor in board.led_turn_terminations.items():
        led = board.leds[square]
        assert led.placement.x_mm == leftmost
        assert resistor.placement.x_mm < leftmost
        served_rows.append(rows.index(led.placement.y_mm) + 1)
    assert served_rows == [2, 4, 6], "rows count from the strip"
