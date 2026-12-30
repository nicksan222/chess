"""Net names follow the shared contract and the squares; the board adds only its own."""

from itertools import pairwise

import pytest

from pcb.board.nets import (
    TERMINATED_TURNS,
    BoardNet,
    led_link,
    led_link_source,
    square_net,
)
from pcb.harness import NetConnection
from shared import dimensions, wiring
from shared.hall_banks import SquarePosition
from shared.wiring import HostSignal

H1, H2, G1, F1 = map(SquarePosition.parse, ("H1", "H2", "G1", "F1"))
CHAIN = tuple(square.position for square in dimensions.BOARD_SQUARES.led_chain)
LABELS = {net.label for net in BoardNet}


def test_every_square_has_its_own_sense_net() -> None:
    assert square_net(H1).label == "SQ_H1"
    assert len({square_net(square) for square in CHAIN}) == 64


def test_every_chain_neighbour_has_its_own_data_and_clock() -> None:
    data, clock = led_link(H1, H2)
    assert (data.label, clock.label) == ("LED_DATA_H1_TO_H2", "LED_CLOCK_H1_TO_H2")
    links = {net for pair in pairwise(CHAIN) for net in led_link(*pair)}
    assert len(links) == 126


@pytest.mark.parametrize(("source", "receiver"), [(H2, H1), (H1, G1), (H1, H1)])
def test_squares_that_are_not_chained_have_no_link(
    source: SquarePosition, receiver: SquarePosition
) -> None:
    with pytest.raises(ValueError, match="is not a valid BoardNet"):
        led_link(source, receiver)


def test_only_the_left_turns_have_a_net_before_their_resistor() -> None:
    turns = [f"{source.name}-{receiver.name}" for source, receiver in TERMINATED_TURNS]
    assert turns == ["G1-F1", "E1-D1", "C1-B1"]
    assert led_link_source(G1, F1).label == "LED_DATA_G1_TO_F1_SRC"
    with pytest.raises(ValueError, match="no series resistor from H1 to H2"):
        led_link_source(H1, H2)


@pytest.mark.parametrize("signal", HostSignal)
def test_every_host_signal_has_a_net_of_its_own_name(signal: HostSignal) -> None:
    assert signal.value in LABELS


@pytest.mark.parametrize("signal", wiring.SIGNALS_WITH_SERIES_RESISTOR)
def test_a_signal_continues_behind_its_series_resistor(signal: HostSignal) -> None:
    assert wiring.behind_series_resistor(signal) in LABELS


@pytest.mark.parametrize("signal", wiring.SIGNALS_WITH_CABLE_RESISTOR)
def test_a_signal_of_the_screen_continues_behind_its_resistor_at_the_ribbon(
    signal: HostSignal,
) -> None:
    assert wiring.behind_cable_resistor(signal) in LABELS


@pytest.mark.parametrize("signal", wiring.SIGNALS_WITH_LEVEL_SHIFTER)
def test_a_line_of_the_touch_bus_continues_behind_its_level_shifter(
    signal: HostSignal,
) -> None:
    assert wiring.on_the_screen_side(signal) in LABELS


def test_every_net_of_the_pi_header_exists() -> None:
    assert {net for net in wiring.HEADER_NETS.values() if net is not None} <= LABELS


def test_the_board_adds_only_the_nodes_that_no_other_domain_names() -> None:
    shared = {
        *(wiring.THREE_VOLT_NET, wiring.FIVE_VOLT_NET, wiring.LED_SUPPLY_NET),
        *(wiring.SCREEN_SUPPLY_NET, wiring.GROUND_NET),
        *(signal.value for signal in HostSignal),
        *map(wiring.behind_series_resistor, wiring.SIGNALS_WITH_SERIES_RESISTOR),
        *map(wiring.behind_cable_resistor, wiring.SIGNALS_WITH_CABLE_RESISTOR),
        *map(wiring.on_the_screen_side, wiring.SIGNALS_WITH_LEVEL_SHIFTER),
        *(wiring.LED_DATA_INPUT_NET, wiring.LED_CLOCK_INPUT_NET),
        *(wiring.LED_DATA_BUFFER_NET, wiring.LED_CLOCK_BUFFER_NET),
        *(wiring.LED_DATA_NET, wiring.LED_CLOCK_NET),
    }
    generated = {square_net(square).label for square in CHAIN}
    generated |= {net.label for pair in pairwise(CHAIN) for net in led_link(*pair)}
    generated |= {led_link_source(*turn).label for turn in TERMINATED_TURNS}
    assert LABELS - shared - generated == {
        "VBUS",
        *("USB_CC1", "USB_CC2"),
        "INPUT_DAMPING",
        *("ROCKER_SUPPLY", "ROCKER_ON"),
        *("SWITCH_GATE", "SWITCH_RAMP", "SWITCH_BASE", "SWITCH_WAIT"),
        *("COMPARATOR_FEED", "COMPARATOR_SUPPLY", "REFERENCE"),
        *("OVERVOLTAGE_SENSE", "OVERVOLTAGE_N"),
        *("LOW_SUPPLY_SENSE", "SUPPLY_GOOD"),
        *("LED_SWITCH_EN", "LED_SWITCH_ILIM"),
    }


def test_no_two_names_mean_the_same_net() -> None:
    # An enum turns a second name for one label into a silent alias.
    assert len(BoardNet.__members__) == len(BoardNet)


def test_every_declared_net_reaches_a_pin() -> None:
    from pcb.board.board import Board

    connected = {
        connection.net
        for part in Board().components()
        for _, connection in part.pin_connections()
        if isinstance(connection, NetConnection)
    }
    assert set(BoardNet) == connected
