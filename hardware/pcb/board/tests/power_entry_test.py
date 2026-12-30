"""The power entry joins exactly the pins listed here, and nothing else.

The tables are written by hand from the pinouts of the makers: Q3 from Diodes DS35416, Q4 from
onsemi MMBT3906LT1/D, U80 from TI SLCS005AH table 4-1, U81 from onsemi TLV431A/D, J6 from the
USB Type-C specification. Pin 1 of a diode is its cathode, the marked end. Pin 1 of a resistor or
capacitor is the end that carries the first net named in its entry.
"""

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import OPEN, nets_of, pins_on

BOARD = Board()

NODES = {
    # Socket, surge clamp and input capacitor. Then the sources of the transistor, the emitter of
    # the one that turns it off, its resistor and the capacitor at the gate. Then the divider
    # of the over-voltage comparator, the supply of both, the rocker, its filter and a test pad.
    BoardNet.VBUS: "J6.A4 J6.A9 J6.B4 J6.B9 D1.1 C141.1 Q3.1 Q3.2 Q3.3 Q4.2 R42.1 C165.1 "
    "R4.1 R47.1 R19.1 C164.1 TP13.1",
    # Nothing but the input capacitor and the resistor that damps it.
    BoardNet.INPUT_DAMPING: "C141.2 R33.1",
    # The drains, the ramp, the share for the low-supply comparator, four capacitors, the Pi's
    # pins 2 and 4, the LED switch and its capacitor, and the fuse of the screen.
    BoardNet.FIVE_VOLTS: "Q3.5 Q3.6 Q3.7 Q3.8 C162.2 R48.1 C2.1 C147.1 C148.1 C1.1 J1.2 J1.4 "
    "U76.1 C149.1 F1.1 TP10.1 TP15.1 TP18.1",
    # One resistor for each CC contact: joined, a marked cable would deliver no power.
    BoardNet.USB_CC1: "J6.A5 R20.1",
    BoardNet.USB_CC2: "J6.B5 R21.1",
    # The gate: its pull-down, its ramp and its hold, and the collector that lifts it to VBUS.
    BoardNet.SWITCH_GATE: "Q3.4 Q4.3 R45.1 R46.1 C165.2 TP17.1",
    BoardNet.SWITCH_RAMP: "R46.2 C162.1",
    # Either comparator turns the switch off through its own resistor.
    BoardNet.SWITCH_BASE: "Q4.1 R42.2 R40.2 R41.2",
    # Nothing but its divider, its capacitor and pin 2: any leakage moves the threshold.
    BoardNet.OVERVOLTAGE_SENSE: "U80.2 R4.2 R5.1 C144.1",
    BoardNet.OVERVOLTAGE_N: "U80.1 R40.1 D3.1",
    # 220 ohm, the rocker, and behind it the load that keeps the node down when it is off.
    BoardNet.ROCKER_SUPPLY: "R19.2 J7.1 TP12.1",
    BoardNet.ROCKER_ON: "J7.2 R8.1 R6.1 C164.2 TP11.1",
    BoardNet.LOW_SUPPLY_SENSE: "U80.5 R6.2 R7.1 R48.2 C154.1 C163.2 D3.2",
    BoardNet.SUPPLY_GOOD: "U80.7 R41.1 R44.1 C163.1",
    BoardNet.SWITCH_WAIT: "R44.2 C161.1",
    # The reference stands on the plus input of the first and the minus input of the second.
    BoardNet.REFERENCE: "U81.1 U81.2 U80.3 U80.6 R43.2",
    BoardNet.COMPARATOR_FEED: "R47.2 D2.2",
    BoardNet.COMPARATOR_SUPPLY: "D2.1 C160.1 U80.8 R43.1",
}


@pytest.mark.parametrize("net", NODES)
def test_each_node_joins_exactly_these_pins(net: BoardNet) -> None:
    assert pins_on(BOARD, net) == set(NODES[net].split())


def test_every_other_end_goes_to_ground() -> None:
    grounded = (
        "J6.A1 J6.A12 J6.B1 J6.B12 J6.SH R20.2 R21.2 D1.2 R33.2 U80.4 U81.3 R45.2 R5.2 C144.2 "
        "R7.2 C154.2 R8.2 C160.2 C161.2 C2.2 C147.2 C148.2 C1.2"
    )
    assert set(grounded.split()) <= pins_on(BOARD, BoardNet.GROUND)


@pytest.mark.parametrize("part", ["Q3", "Q4", "U80", "U81", "D2", "D3"])
def test_no_pin_of_the_input_switch_stays_open(part: str) -> None:
    assert OPEN not in nets_of(BOARD, part).values()
