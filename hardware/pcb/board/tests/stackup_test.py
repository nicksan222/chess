"""The stack is the one of the data sheet, as the board house presses it."""

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.stackup import COPPER_LAYERS, COPPER_MM, PLANE_NETS, STACKUP
from pcb.harness.base.pcbnew.stackup import StackKind
from shared import dimensions


def test_six_layers_fit_the_board_thickness() -> None:
    assert COPPER_LAYERS == 6
    thickness = sum(layer.thickness_mm for layer in STACKUP.layers)
    # JLCPCB states 10 % for the finished board.
    assert abs(thickness - dimensions.PCB_THICKNESS_MM) < 0.16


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
