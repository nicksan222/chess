"""Every supply pin, ground pin and strapped input is on the rail that its data sheet asks for.

The table is written from the makers' pin tables. It names every pin that belongs on a rail,
so a signal pin that lands on one is noticed as well. Voltages are not part of it.
"""

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.faults import miswired
from pcb.board.tests.reading import nets_of, placed_parts
from pcb.harness import Circuit

BOARD = Board()
RAILS = {"VBUS", "+5V", "LED_5V", "SCREEN_5V", "+3V3", "GND"}
# Products that have no supply of their own and may join any net.
PASSIVE = ("RES_", "CAP_", "COPPER_TEST_PAD")

PINS_ON_RAILS = {
    # TI SLVSDC7H, table 5-1, SOT-23.
    "HALL_SENSOR": {"+3V3": "1", "GND": "3"},
    # TI SCPS233E, page 4.
    "TCA9554": {"+3V3": "16", "GND": "8"},
    # Opsco SK9822-001 B/1, page 4.
    "SK9822": {"LED_5V": "4", "GND": "3"},
    # TI SCLS264R, table 4-1. On the rail of the LEDs it cannot drive them while they are off.
    # Pins 1 and 4 enable the two used channels, 10 and 13 switch the others off, and 9 and 12
    # are the inputs of those.
    "AHCT125": {"LED_5V": "14 10 13", "GND": "7 1 4 9 12"},
    # Diodes DS35416, page 1: sources and drains. The other way round its body diode would join
    # the two supplies.
    "INPUT_TRANSISTOR": {"VBUS": "1 2 3", "+5V": "5 6 7 8"},
    # onsemi MMBT3906LT1/D, style 6: the emitter.
    "PNP_TRANSISTOR": {"VBUS": "2"},
    # TI SLCS005AH, table 4-1. Pin 8 hangs on VBUS behind a resistor and a diode, so the
    # comparators still work when a short pulls VBUS down.
    "DUAL_COMPARATOR": {"GND": "4"},
    # onsemi TLV431A/D, page 1: the anode.
    "SHUNT_REFERENCE": {"GND": "3"},
    # Both diodes join signals.
    "SIGNAL_DIODE": {},
    # TI SLVS841G, page 4, SOT-23: input, output, ground.
    "LED_CURRENT_SWITCH": {"+5V": "1", "LED_5V": "6", "GND": "2"},
    # Littelfuse SMBJ20A, page 1: the band is the cathode, pin 1 here.
    "TVS_20V": {"VBUS": "1", "GND": "2"},
    # ProTek 05150, page 1. Its pin 5 stays open, because the touch bus rests at 5 V.
    "TOUCH_ESD_ARRAY": {"GND": "2"},
    # Littelfuse 1206L: either end. Its second one is the screen's.
    "SCREEN_FUSE": {"+5V": "1", "SCREEN_5V": "2"},
    # onsemi BSS138LT1/D, page 1: the gate. At 5 V it would let 5 V pass to the Pi.
    "TOUCH_BUS_MOSFET": {"+3V3": "1"},
    # USB Type-C: four contacts each, and the shell.
    "USB_C_RECEPTACLE": {"VBUS": "A4 A9 B4 B9", "GND": "A1 A12 B1 B12 SH"},
    # Raspberry Pi documentation, 40-pin header.
    "PI_SOCKET": {
        "+3V3": "1 17",
        "+5V": "2 4",
        "GND": "6 9 14 20 25 30 34 39",
    },
    # MSP3526, schematic of 2023-03-27, P2. Behind the fuse, for a plug that is one pin off.
    "DISPLAY_CONNECTOR": {"SCREEN_5V": "1", "GND": "2"},
    # The adapter has a supply of its own.
    "UART_PADS": {"GND": "1"},
    # The rocker switches a signal, not a supply.
    "ROCKER_HEADER": {},
}
# The address pins go to either rail. `sensing_test.py` reads the address that they give.
ADDRESS_PINS = {"TCA9554": {"1", "2", "3"}}


def on_wrong_rails(circuit: Circuit[BoardNet]) -> set[str]:
    """Parts whose pins on the rails differ from the table, or that are not in it."""
    wrong: set[str] = set()
    for part in placed_parts(circuit):
        product = part.definition.product.key
        if product.startswith(PASSIVE):
            continue
        found = {
            pin: net
            for pin, net in nets_of(circuit, part.reference).items()
            if net in RAILS and pin not in ADDRESS_PINS.get(product, ())
        }
        rails = PINS_ON_RAILS.get(product)
        if rails is None or found != {
            pin: rail for rail, pins in rails.items() for pin in pins.split()
        }:
            wrong.add(part.reference)
    return wrong


def test_every_chip_and_connector_has_its_supply_and_ground() -> None:
    assert on_wrong_rails(BOARD) == set()


def test_the_table_has_no_product_that_the_board_lost() -> None:
    assert PINS_ON_RAILS.keys() <= {
        part.definition.product.key for part in placed_parts(BOARD)
    }


@pytest.mark.parametrize(
    "fault",
    [
        {"U69.3": "open"},
        {"U6.4": "+5V"},
        {"HS64.1": "+5V"},
        {"HS1.1": "GND", "HS1.3": "+3V3"},
        {"U1.16": "LED_5V"},
        {"U5.14": "+5V"},
        {"U5.10": "GND"},
        {"U76.1": "LED_5V", "U76.6": "+5V"},
        {"Q3.1": "+5V", "Q3.5": "VBUS"},
        {"Q3.6": "open"},
        {"Q4.2": "+5V"},
        {"U80.8": "VBUS"},
        {"U80.4": "open"},
        {"U81.3": "REFERENCE"},
        {"D2.1": "+5V"},
        {"D1.1": "GND", "D1.2": "VBUS"},
        {"U77.5": "+5V"},
        {"J5.1": "+5V"},
        {"J5.1": "+3V3"},
        {"J5.1": "GND", "J5.2": "SCREEN_5V"},
        {"F1.1": "+3V3"},
        {"Q10.1": "SCREEN_5V"},
        {"Q11.1": "TOUCH_SCL_CABLE", "Q11.2": "+3V3"},
        {"J6.A8": "GND"},
        {"J1.17": "+5V"},
        {"J8.2": "+3V3"},
        {"J7.1": "VBUS"},
    ],
    ids=str,
)
def test_a_pin_on_a_wrong_rail_is_noticed(fault: dict[str, str]) -> None:
    with miswired(BOARD, fault):
        assert on_wrong_rails(BOARD) == {name.split(".")[0] for name in fault}


def test_a_new_product_needs_a_row(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(PINS_ON_RAILS, "ROCKER_HEADER")
    assert on_wrong_rails(BOARD) == {"J7"}
