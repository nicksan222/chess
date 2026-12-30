"""A repairer finds the circuit of a fault on one page of the schematic."""

from pcb.board.board import Board
from pcb.board.tests.reading import nets_of, placed_parts

BOARD = Board()


def page_of(reference: str) -> set[str]:
    (page,) = (page for page in BOARD.sheets if reference in page.references)
    return set(page.references)


def test_every_part_is_on_one_page() -> None:
    drawn = [reference for page in BOARD.sheets for reference in page.references]
    assert sorted(drawn) == sorted(part.reference for part in placed_parts(BOARD))


def test_the_parts_of_a_function_share_a_page() -> None:
    assert {"J6", "D1", "Q3", "Q4", "U80", "U81", "R4", "C1", "J7"} <= page_of("J6")
    assert {"J5", "R26", "R27", "R35", "R36", "U77"} <= page_of("J5")
    assert {"U76", "R22", "C140", "U5", "R28", "R37", "R38"} <= page_of("U76")


def test_an_expander_shares_its_page_with_its_sensors() -> None:
    for expander in BOARD.sensor_banks.values():
        nets = nets_of(BOARD, expander.reference).values()
        inputs = {net for net in nets if net.startswith("SQ_")}
        page = page_of(expander.reference)
        sensors = {
            sensor.reference
            for sensor in BOARD.sensors.values()
            if inputs.intersection(nets_of(BOARD, sensor.reference).values())
        }
        assert len(sensors) == 8
        assert sensors <= page


def test_a_page_of_leds_is_one_row_of_the_chain() -> None:
    first = page_of(BOARD.leds["H1"].reference)
    assert first == {
        part.reference
        for parts in (BOARD.leds, BOARD.led_bypasses)
        for square, part in parts.items()
        if square.startswith("H")
    }
    last_led_of_row = BOARD.leds["G1"]
    turn = BOARD.led_turn_terminations["G1"]
    assert turn.reference in page_of(last_led_of_row.reference)


def test_every_part_of_a_square_names_it() -> None:
    for parts in (BOARD.leds, BOARD.led_bypasses, BOARD.sensors, BOARD.sensor_bypasses):
        assert all(square in part.purpose for square, part in parts.items())
