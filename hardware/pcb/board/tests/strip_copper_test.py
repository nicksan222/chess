"""The copper of the strip joins its parts, crosses nothing and stays short where asked.

Supplies are left out of the first check: planes and pours join them, which only KiCad
can fill.
"""

from collections.abc import Callable
from dataclasses import replace
from math import dist

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.shop_limits import OUTSIDE_GAP
from pcb.board.stackup import PLANE_NETS
from pcb.board.tests.planned_copper import (
    Piece,
    package_copper,
    pads_of,
    pieces_of,
    separate_parts,
    too_close,
)
from pcb.board.wiring import routing_plan
from pcb.board.wiring.copper import joined
from pcb.board.wiring.display import display_copper
from pcb.board.wiring.led_supply import led_supply_copper
from pcb.board.wiring.power_entry import power_entry_copper
from pcb.board.wiring.strip import strip_copper
from pcb.harness import CopperLayer, RouteStage

BOARD = Board()
PADS = pads_of(BOARD)
PACKAGES = package_copper(BOARD)
SIGNALS = {pad.net for pad in PADS.values()} - {
    net.label for net in (*PLANE_NETS, BoardNet.VBUS)
}
LEAST_GAP_MM = OUTSIDE_GAP.board_mm

STRIP = joined(
    (
        strip_copper(),
        display_copper(BOARD),
        power_entry_copper(BOARD),
        led_supply_copper(BOARD),
    )
)


def open_nets(stage: RouteStage) -> set[str]:
    pieces = (*pieces_of(stage, PADS), *PACKAGES, *PADS.values())
    return {net for net in SIGNALS if separate_parts(net, pieces) > 1}


def test_every_signal_of_the_board_is_joined() -> None:
    whole_board = joined(routing_plan(BOARD).stages)
    assert not open_nets(whole_board)


def test_the_strip_alone_leaves_only_the_squares_open() -> None:
    left = open_nets(STRIP)
    assert {"I2C_SDA", "SQ_A1", "LED_DATA_H1_TO_H2"} <= left
    assert not left & {"SWITCH_GATE", "REFERENCE", "LED_CLK_5V", "ROCKER_ON", "USB_CC1"}
    assert not left & {"SCREEN_5V", "TOUCH_SDA", "TOUCH_SDA_CABLE", "TOUCH_SDA_5V"}


@pytest.mark.parametrize(
    "net", ["OVERVOLTAGE_SENSE", "LED_FAULT_N", "SCREEN_5V", "TOUCH_RST_N", "UART_RX"]
)
def test_a_missing_track_leaves_its_net_open(net: str) -> None:
    lost = next(path for path in STRIP.paths if path.net.label == net)
    kept = tuple(path for path in STRIP.paths if path is not lost)
    assert net in open_nets(replace(STRIP, paths=kept))


def strip_pieces(stage: RouteStage) -> tuple[Piece, ...]:
    return (*pieces_of(stage, PADS), *PACKAGES, *PADS.values())


def test_no_two_nets_of_the_strip_touch() -> None:
    assert not too_close(strip_pieces(STRIP), LEAST_GAP_MM)


def _swapped_resistor_nets(stage: RouteStage) -> RouteStage:
    """The clock's resistor in the place of the data's, so that both lines cross."""
    other = {
        BoardNet.LED_CLK_5V: BoardNet.LED_DATA_5V,
        BoardNet.LED_DATA_5V: BoardNet.LED_CLK_5V,
    }
    paths = tuple(
        replace(path, net=other.get(path.net, path.net))
        if isinstance(path.net, BoardNet)
        else path
        for path in stage.paths
    )
    return replace(stage, paths=paths)


def _all_on_top(stage: RouteStage) -> RouteStage:
    paths = tuple(replace(path, layer=CopperLayer.TOP) for path in stage.paths)
    return replace(stage, paths=paths)


@pytest.mark.parametrize("change", [_swapped_resistor_nets, _all_on_top])
def test_lines_that_cross_are_found(
    change: Callable[[RouteStage], RouteStage],
) -> None:
    assert too_close(strip_pieces(change(STRIP)), LEAST_GAP_MM)


def length_mm(net: BoardNet) -> float:
    """All tracks of a net, with those of the packages."""
    pieces = (*pieces_of(STRIP, PADS), *PACKAGES)
    return sum(
        dist(piece.start, piece.end) for piece in pieces if piece.net == net.label
    )


def test_the_parts_at_the_inputs_of_the_comparators_are_close() -> None:
    """TI asks for it (LM393B, SLCS005AH, section 7.2.5.1): noise there moves the limits.

    The low-supply node may be longer, because it has ten times the capacitance.
    """
    assert length_mm(BoardNet.OVERVOLTAGE_SENSE) < 10
    assert length_mm(BoardNet.COMPARATOR_SUPPLY) < 10
    assert length_mm(BoardNet.REFERENCE) < 15
    assert length_mm(BoardNet.LOW_SUPPLY_SENSE) < 25


def layer_changes(net: BoardNet) -> int:
    return sum(via.net is net for via in STRIP.vias)


def test_the_five_volt_clock_never_leaves_the_top() -> None:
    assert layer_changes(BoardNet.LED_CLK_5V) == 0
    assert layer_changes(BoardNet.LED_DATA_5V) == 0
    assert layer_changes(BoardNet.LED_CLK_R) == 2
