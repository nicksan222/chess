"""The stack is the one of PCBWay's table, and the board is one that it is meant for."""

from math import isclose
from pathlib import Path

import pcbnew

from pcb.board.board import Board
from pcb.board.layout import OUTLINE
from pcb.board.nets import BoardNet
from pcb.board.stackup import COPPER_LAYERS, COPPER_MM, PLANE_NETS, STACKUP
from pcb.harness.base.pcbnew.stackup import StackKind
from shared import dimensions

# PCBWay's table, see `stackup.py`: how much copper the inner layers of this stack keep. For
# less copper it has another row, with more resin between the layers.
LEAST_COPPER_SHARE = 0.60


def planes_on(board: pcbnew.BOARD, layer: int) -> list[pcbnew.ZONE]:
    return [
        zone
        for zone in board.Zones()
        if zone.IsOnLayer(layer) and not zone.GetIsRuleArea()
    ]


def copper_shares(board: pcbnew.BOARD) -> dict[str, float]:
    """The part of the board that is copper, for each inner layer."""
    openings = sum(cut.width_mm * cut.height_mm for cut in OUTLINE.cutouts)
    board_mm2 = OUTLINE.width_mm * OUTLINE.height_mm - openings
    nm2_per_mm2 = pcbnew.FromMM(1) ** 2
    shares: dict[str, float] = {}
    for layer in tuple(board.GetEnabledLayers().CuStack())[1:-1]:
        fills = [
            zone.GetFilledPolysList(layer).Area() for zone in planes_on(board, layer)
        ]
        shares[board.GetLayerName(layer)] = sum(fills) / nm2_per_mm2 / board_mm2
    return shares


def test_six_layers_make_the_board_thickness() -> None:
    assert COPPER_LAYERS == 6
    thickness = sum(layer.thickness_mm for layer in STACKUP.layers)
    assert isclose(thickness, dimensions.PCB_THICKNESS_MM)


def test_the_losses_are_calculated_with_the_copper_of_the_stack() -> None:
    copper = [
        layer.thickness_mm for layer in STACKUP.layers if layer.kind is StackKind.COPPER
    ]
    assert list(COPPER_MM.values()) == copper
    assert [layer.value for layer in COPPER_MM] == [
        "top",
        "inner_1",
        "inner_2",
        "inner_3",
        "inner_4",
        "bottom",
    ]


def test_every_net_with_a_plane_is_named() -> None:
    planes: set[BoardNet] = {plane.net for plane in Board().layout.planes}
    assert set(PLANE_NETS) <= planes


def test_the_inner_layers_keep_the_copper_that_this_stack_is_for(
    routed_file: Path,
) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    shares = copper_shares(board)
    assert len(shares) == COPPER_LAYERS - 2
    assert min(shares.values()) > LEAST_COPPER_SHARE
    # Without the plane under the squares, In2 keeps only that of the strip.
    under_squares = next(
        plane
        for plane in planes_on(board, pcbnew.In2_Cu)
        if plane.GetNetname() == BoardNet.LED_5V.label
    )
    board.Remove(under_squares)
    assert copper_shares(board)["In2.Cu"] < LEAST_COPPER_SHARE
