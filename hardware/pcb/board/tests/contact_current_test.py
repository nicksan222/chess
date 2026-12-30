"""No contact of a connector carries more than its maker allows.

The ratings and the pins are typed from the makers' drawings and pinouts. Contacts side by
side share the current equally here, although a worn one takes less. So each group also has
to carry the largest normal load with one contact missing, as after one bad solder joint.
"""

from dataclasses import dataclass
from enum import StrEnum

import pytest

from pcb.board.board import Board
from pcb.board.nets import UNUSED, BoardNet
from pcb.board.power.contract import resistance
from pcb.board.power.supply import DISPLAY_AMPS, PI_3B_PEAK_AMPS, SENSOR_AMPS
from pcb.board.power.supply_faults import RATED_27W
from pcb.board.power.usb_inrush import WRONG_SUPPLY_VOLTS
from pcb.board.supply_holes import SCREEN_AMPS
from pcb.board.tests.board_states import THREE_VOLT_BUDGET_AMPS, joined_pins
from pcb.board.tests.reading import placed_parts, rewire
from pcb.harness import Net
from shared.electronics import RaspberryPiHeaderPin, UsbCReceptaclePin
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

BOARD = Board()

# Nothing on the board limits an overload that leaves +5V up, so the larger of the approved
# supplies decides how much it draws.
FAULT_AMPS = RATED_27W.amps
PI_AMPS = PI_3B_PEAK_AMPS + DISPLAY_AMPS + SENSOR_AMPS
BOARD_AMPS = PI_AMPS + LED_FRAME_AMPS_MAX
# A lead of the rocker on ground, with the wrong supply on the plug.
ROCKER_AMPS = WRONG_SUPPLY_VOLTS / resistance(Ref.ROCKER_SERIES).minimum

# HRO TYPE-C-31-M-12 drawing, note 4-1: 5 A. That can only mean the whole connector, so its
# four supply contacts together.
USB_CONTACT_AMPS = 5 / 4
# ZHOURI 2.54-2*N drawing ZRLCGY2025-06-17-CJ. For its own pins Raspberry Pi gives nothing.
HEADER_CONTACT_AMPS = 2.5
# The lowest rating among the headers that `display_connector.py` allows: the drawings of Wurth,
# Kinghelm and XFCN. The ribbon has no rating.
RIBBON_CONTACT_AMPS = 3.0
# JST XH, page 1, with wire of AWG 22.
ROCKER_CONTACT_AMPS = 3.0


@dataclass(frozen=True)
class Group:
    """The contacts of one connector that share the current of one net.

    ``normal_amps`` is for a group that can lose a contact and still work.
    """

    pins: str
    contact_amps_max: float
    fault_amps: float
    normal_amps: float = 0.0


GROUPS = {
    ("J6", BoardNet.VBUS): Group(
        "A4 A9 B4 B9", USB_CONTACT_AMPS, FAULT_AMPS, BOARD_AMPS
    ),
    # The shell touches ground too, but it has no rating.
    ("J6", BoardNet.GROUND): Group(
        "A1 A12 B1 B12", USB_CONTACT_AMPS, FAULT_AMPS, BOARD_AMPS
    ),
    ("J1", BoardNet.FIVE_VOLTS): Group("2 4", HEADER_CONTACT_AMPS, FAULT_AMPS, PI_AMPS),
    ("J1", BoardNet.THREE_VOLTS_THREE): Group(
        "1 17", HEADER_CONTACT_AMPS, THREE_VOLT_BUDGET_AMPS, THREE_VOLT_BUDGET_AMPS
    ),
    ("J1", BoardNet.GROUND): Group(
        "6 9 14 20 25 30 34 39", HEADER_CONTACT_AMPS, FAULT_AMPS, PI_AMPS
    ),
    ("J5", BoardNet.SCREEN_5V): Group("1", RIBBON_CONTACT_AMPS, SCREEN_AMPS),
    ("J5", BoardNet.GROUND): Group("2", RIBBON_CONTACT_AMPS, SCREEN_AMPS),
    ("J7", BoardNet.ROCKER_SUPPLY): Group("1", ROCKER_CONTACT_AMPS, ROCKER_AMPS),
    ("J7", BoardNet.ROCKER_ON): Group("2", ROCKER_CONTACT_AMPS, ROCKER_AMPS),
}
SUPPLY_NETS = {net for _, net in GROUPS} | {BoardNet.LED_5V}


def connector_nets(board: Board) -> dict[str, dict[str, Net]]:
    """The pins of every connector. J8 is left out: bare holes for a serial adapter."""
    return {
        part.reference: joined_pins(part)
        for part in placed_parts(board)
        if part.reference.startswith("J") and part.reference != "J8"
    }


def overloaded_groups(board: Board) -> dict[tuple[str, Net], str]:
    connectors = connector_nets(board)
    found: dict[tuple[str, Net], str] = {}
    for (connector, net), group in GROUPS.items():
        nets = connectors[connector]
        contacts = sum(nets.get(pin) is net for pin in group.pins.split())
        loads = [(group.fault_amps, contacts)]
        if contacts > 1:
            loads.append((group.normal_amps, contacts - 1))
        for amps, sharing in loads:
            if amps > sharing * group.contact_amps_max:
                found[connector, net] = f"{amps:.2f} A through {sharing} contacts"
    return found


def test_every_supply_net_at_a_connector_has_a_rating() -> None:
    assert GROUPS.keys() == {
        (connector, net)
        for connector, nets in connector_nets(BOARD).items()
        for net in nets.values()
        if net in SUPPLY_NETS
    }


def test_no_contact_carries_more_than_its_rating() -> None:
    assert not overloaded_groups(BOARD)


@pytest.mark.parametrize(
    ("connector", "pins", "net"),
    [
        (Ref.HOST_GPIO_HEADER, [RaspberryPiHeaderPin.FIVE_VOLTS], BoardNet.FIVE_VOLTS),
        (
            Ref.POWER_INPUT,
            [UsbCReceptaclePin.VBUS_A4, UsbCReceptaclePin.VBUS_A9],
            BoardNet.VBUS,
        ),
    ],
)
def test_contacts_that_are_not_joined_are_found(
    connector: Ref, pins: list[StrEnum], net: BoardNet
) -> None:
    board = Board()
    rewire(board.strip_parts[connector], dict.fromkeys(pins, UNUSED))
    assert overloaded_groups(board).keys() == {(connector.value, net)}
