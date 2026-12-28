"""The power entry joins exactly the pins listed here, and nothing else.

The tables are written by hand from the pinouts of the makers: U74 from TI
SLVSFC9C table 5-1, J6 from the USB Type-C specification. Pin 1 of a resistor or capacitor
is the end that carries the first net named in its entry.
"""

from math import dist

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import OPEN, nets_of, pins_on
from pcb.harness.components.capacitor import CapacitorPin
from shared.electronics.efuse import EfusePin
from shared.electronics.references import ComponentReference as Ref

BOARD = Board()

NODES = {
    # Socket, surge clamp, two input capacitors, eFuse, divider, rocker, test pad.
    BoardNet.VBUS: "J6.A4 J6.A9 J6.B4 J6.B9 D1.1 C141.1 C153.1 U74.5 R4.1 R19.1 TP13.1",
    # Nothing but the large input capacitor and the resistor that damps it. The small one, C153,
    # stays without a resistor: the eFuse needs it for its fast edges.
    BoardNet.INPUT_DAMPING: "C141.2 R33.1",
    # eFuse, four capacitors, the Pi's pins 2 and 4, the LED switch and its capacitor.
    BoardNet.FIVE_VOLTS: "U74.6 C2.1 C147.1 C148.1 C1.1 J1.2 J1.4 U76.1 C149.1 "
    "TP10.1 TP15.1 TP18.1",
    # One resistor for each CC contact: joined, a marked cable would deliver no power.
    BoardNet.USB_CC1: "J6.A5 R20.1",
    BoardNet.USB_CC2: "J6.B5 R21.1",
    # 220 ohm, the rocker, and behind it the load that keeps the node down when it is off.
    BoardNet.ROCKER_SUPPLY: "R19.2 J7.1 TP12.1",
    BoardNet.ROCKER_ON: "J7.2 R8.1 R6.1 TP11.1",
    BoardNet.EFUSE_EN: "R6.2 R7.1 C154.1 U74.1",
    # Nothing but its divider, its capacitor and pin 2: any leakage moves the threshold.
    BoardNet.EFUSE_OVLO: "R4.2 R5.1 C144.1 U74.2",
    BoardNet.EFUSE_FAULT_N: "U74.4 R24.2 TP17.1",
    BoardNet.EFUSE_DVDT: "U74.7 C142.1",
    BoardNet.EFUSE_ILM: "U74.9 R3.1",
    BoardNet.EFUSE_ITIMER: "U74.10 C143.1",
}


@pytest.mark.parametrize("net", NODES)
def test_each_node_joins_exactly_these_pins(net: BoardNet) -> None:
    assert pins_on(BOARD, net) == set(NODES[net].split())


def test_every_other_end_goes_to_ground() -> None:
    grounded = (
        "J6.A1 J6.A12 J6.B1 J6.B12 J6.SH R20.2 R21.2 D1.2 R33.2 C153.2 U74.8 "
        "R3.2 C142.2 C143.2 C144.2 R5.2 R7.2 C154.2 R8.2 C2.2 C147.2 C148.2 C1.2"
    )
    assert set(grounded.split()) <= pins_on(BOARD, BoardNet.GROUND)


def test_the_small_input_capacitor_stands_nearer_to_the_efuse() -> None:
    place = BOARD.strip_parts[Ref.INPUT_EFUSE].pin_position(EfusePin.INPUT)
    small, large = (
        BOARD.strip_parts[reference].pin_position(CapacitorPin.TERMINAL_A)
        for reference in (Ref.INPUT_BYPASS, Ref.INPUT_CAPACITOR)
    )
    efuse = (place.x_mm, place.y_mm)
    assert dist((small.x_mm, small.y_mm), efuse) < dist((large.x_mm, large.y_mm), efuse)


def test_the_fault_pin_is_pulled_up_to_the_supply_of_the_pi() -> None:
    assert nets_of(BOARD, "R24") == {"1": "+3V3", "2": "EFUSE_FAULT_N"}


def test_only_the_auxiliary_pin_of_the_efuse_stays_open() -> None:
    # The substitute has another function on pin 3; left open, both parts work.
    pins = nets_of(BOARD, "U74")
    assert {pin for pin, net in pins.items() if net == OPEN} == {"3"}
