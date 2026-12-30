"""Bare copper pads to measure the supplies and the switching nodes on.

The shared contract reserves the places and the table below names the net of each. A pad
needs a net that is at hand there, as a plane or as the track of a part nearby. The clocks,
the sensor bus and the nodes of the comparators have none: a pad's track would disturb them.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.placement import board_placement
from pcb.components.connectors.copper_test_pad import CopperTestPad
from shared import dimensions

if TYPE_CHECKING:
    from pcb.board.board import Board

# Lower numbers belonged to bought test points and stay retired.
FIRST_PAD_NUMBER = 8

# In the order of the places in the shared contract.
PROBED_NETS = (
    # A row at the front edge, from the left: the supplies, then the rocker's circuit.
    # Ground lies between 3.3 V and 5 V: a probe that joins those two destroys the Pi.
    BoardNet.THREE_VOLTS_THREE,
    BoardNet.GROUND,
    BoardNet.FIVE_VOLTS,
    BoardNet.ROCKER_ON,
    BoardNet.ROCKER_SUPPLY,
    BoardNet.VBUS,
    # Beside the LED switch: its output, its input and their ground.
    BoardNet.LED_5V,
    BoardNet.FIVE_VOLTS,
    BoardNet.GROUND,
    # Beside the input switch: its gate, which tells whether something holds it off.
    BoardNet.SWITCH_GATE,
    BoardNet.FIVE_VOLTS,
    # Beside the console, whose ground pad is next to it.
    BoardNet.THREE_VOLTS_THREE,
)


def add_probe_pads(board: Board) -> None:
    for number, (net, place) in enumerate(
        zip(PROBED_NETS, dimensions.TEST_PAD_POSITIONS_MM, strict=True),
        start=FIRST_PAD_NUMBER,
    ):
        board.place(
            CopperTestPad,
            reference=f"TP{number}",
            placement=board_placement(*place),
            purpose=f"Test pad of {net.label}",
            net=net,
        )
