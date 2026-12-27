"""The planned copper of the squares joins every sensor and LED and crosses nothing."""

from collections.abc import Callable
from dataclasses import replace

import pytest

from pcb.board.board import Board
from pcb.board.layout import screw_holes
from pcb.board.nets import BoardNet
from pcb.board.tests.planned_copper import (
    Piece,
    pads_of,
    pieces_of,
    separate_parts,
    too_close,
)
from pcb.board.wiring.copper import joined
from pcb.board.wiring.leds import chain_copper
from pcb.board.wiring.sensing import bus_copper, sense_copper
from pcb.board.wiring.strip import strip_copper
from pcb.harness import CopperLayer, RouteStage

BOARD = Board()
PADS = pads_of(BOARD)
# The finest gap of the areas around the expanders.
LEAST_GAP_MM = 0.20


def nets_in(stage: RouteStage) -> set[str]:
    return {piece.net for piece in pieces_of(stage, PADS)}


def with_pads(stage: RouteStage, nets: set[str]) -> tuple[Piece, ...]:
    """The copper of a stage and every pad of some nets."""
    pads = (pad for pad in PADS.values() if pad.net in nets)
    return (*pieces_of(stage, PADS), *pads)


def open_nets(stage: RouteStage, nets: set[str]) -> set[str]:
    pieces = with_pads(stage, nets)
    return {net for net in nets if separate_parts(net, pieces) > 1}


def test_every_sensor_reaches_its_expander() -> None:
    stage = sense_copper(BOARD)
    nets = nets_in(stage)
    assert len(nets) == 64
    assert not open_nets(stage, nets)
    assert open_nets(replace(stage, vias=stage.vias[1:]), nets) == {"SQ_H1"}


def test_the_bus_of_the_strip_reaches_every_expander() -> None:
    stage = joined((bus_copper(BOARD), strip_copper()))
    nets = {BoardNet.I2C_SDA.label, BoardNet.I2C_SCL.label}
    assert not open_nets(stage, nets)
    assert open_nets(replace(stage, vias=stage.vias[1:]), nets)


def test_the_led_chain_is_joined_from_the_first_to_the_last() -> None:
    stage = chain_copper(BOARD)
    nets = nets_in(stage)
    # Data and clock of 63 links; at the three left turns data has a net on either side
    # of its resistor.
    assert len(nets) == 2 * 63 + 3
    assert not open_nets(stage, nets)
    assert len(open_nets(replace(stage, links=stage.links[1:]), nets)) == 1


def test_the_led_chain_needs_no_layer_change() -> None:
    stage = chain_copper(BOARD)
    assert not stage.vias
    assert {path.layer for path in stage.paths} == {CopperLayer.TOP}


def _all_copper() -> RouteStage:
    return joined((sense_copper(BOARD), bus_copper(BOARD), chain_copper(BOARD)))


def test_no_two_nets_of_the_squares_touch() -> None:
    stage = _all_copper()
    assert not too_close(with_pads(stage, nets_in(stage)), LEAST_GAP_MM)


def _on_one_side(stage: RouteStage) -> RouteStage:
    """Lines that cross must not lie on the same side."""
    paths = tuple(replace(path, layer=CopperLayer.TOP) for path in stage.paths)
    return replace(stage, paths=paths)


def _on_one_net(stage: RouteStage) -> RouteStage:
    first, *others = stage.vias
    other = next(via.net for via in others if via.net is not first.net)
    return replace(stage, vias=(replace(first, net=other), *others))


@pytest.mark.parametrize("change", [_on_one_side, _on_one_net])
def test_copper_that_touches_is_found(
    change: Callable[[RouteStage], RouteStage],
) -> None:
    stage = change(_all_copper())
    assert too_close(with_pads(stage, nets_in(stage)), LEAST_GAP_MM)


def under_washers(stage: RouteStage) -> set[str]:
    """Nets whose copper reaches below the steel washer of a board screw."""
    washers = [
        Piece("", frozenset({CopperLayer.TOP}), at, at, 11.0)
        for hole in screw_holes()
        for at in ((hole.center.x_mm, hole.center.y_mm),)
    ]
    return {
        piece.net
        for piece in pieces_of(stage, PADS)
        for washer in washers
        if piece.layers & washer.layers and piece.gap_mm(washer) < 0
    }


def test_the_led_links_bend_round_the_screws() -> None:
    stage = chain_copper(BOARD)
    assert not under_washers(stage)
    straight = tuple(
        replace(path, points=(path.points[0], path.points[-1])) for path in stage.paths
    )
    assert under_washers(replace(stage, paths=straight))
