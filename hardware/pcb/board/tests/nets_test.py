"""Generated net names follow the squares; hand-written names cover the rest."""

from itertools import pairwise

import pytest

from pcb.board.board import Board
from pcb.board.nets import (
    TERMINATED_TURNS,
    BoardNet,
    led_link,
    led_link_source,
    square_net,
)
from pcb.harness import NetConnection
from shared import dimensions
from shared.hall_banks import SquarePosition

A1, B1, A2, A3 = map(SquarePosition.parse, ("A1", "B1", "A2", "A3"))
CHAIN = tuple(square.position for square in dimensions.BOARD_SQUARES.led_chain)


def test_every_square_has_its_own_sense_net() -> None:
    assert square_net(A1).label == "SQ_A1"
    assert len({square_net(square) for square in CHAIN}) == 64


def test_every_chain_neighbour_has_its_own_data_and_clock() -> None:
    data, clock = led_link(A1, B1)
    assert (data.label, clock.label) == ("LED_DATA_A1_TO_B1", "LED_CLOCK_A1_TO_B1")
    links = {net for pair in pairwise(CHAIN) for net in led_link(*pair)}
    assert len(links) == 126


@pytest.mark.parametrize(("source", "receiver"), [(B1, A1), (A1, A2), (A1, A1)])
def test_squares_that_are_not_chained_have_no_link(
    source: SquarePosition, receiver: SquarePosition
) -> None:
    with pytest.raises(ValueError, match="is not a valid BoardNet"):
        led_link(source, receiver)


def test_only_the_left_turns_have_a_net_before_their_resistor() -> None:
    turns = [f"{source.name}-{receiver.name}" for source, receiver in TERMINATED_TURNS]
    assert turns == ["A2-A3", "A4-A5", "A6-A7"]
    assert led_link_source(A2, A3).label == "LED_DATA_A2_TO_A3_SRC"
    with pytest.raises(ValueError, match="no series resistor from A1 to B1"):
        led_link_source(A1, B1)


def test_every_declared_net_reaches_a_pin() -> None:
    connected = {
        connection.net
        for part in Board().components()
        for _, connection in part.pin_connections()
        if isinstance(connection, NetConnection)
    }
    assert set(BoardNet) == connected
