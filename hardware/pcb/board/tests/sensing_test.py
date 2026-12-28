"""Every sensor is read by the expander input that this table names."""

from math import dist

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.reading import OPEN, nets_of, pins_on, square_under
from pcb.harness.components.capacitor import CapacitorPin
from shared.electronics import Tca9554Pin
from shared.electronics.hall_sensor import HallSensorPin

BOARD = Board()

# I2C address, then the squares that inputs P0 to P7 read.
BANKS = """
0x20  H1 H2 G1 G2 H3 H4 G3 G4
0x21  H5 H6 G5 G6 H7 H8 G7 G8
0x22  F1 F2 E1 E2 F3 F4 E3 E4
0x23  F5 F6 E5 E6 F7 F8 E7 E8
0x24  D1 D2 C1 C2 D3 D4 C3 C4
0x25  D5 D6 C5 C6 D7 D8 C7 C8
0x26  B1 B2 A1 A2 B3 B4 A3 A4
0x27  B5 B6 A5 A6 B7 B8 A7 A8
"""
EXPANDERS = ("U1", "U2", "U3", "U4", "U70", "U71", "U72", "U73")
# TI SCPS233 pin table, TSSOP-16: A0 to A2 on pins 1 to 3, P0 to P7 around the ground.
ADDRESS_PINS = ("1", "2", "3")
INPUT_PINS = ("4", "5", "6", "7", "9", "10", "11", "12")


def address_of(reference: str) -> int:
    """What the strapped address pins add to the fixed part of the TCA9554's address."""
    pins = nets_of(BOARD, reference)
    levels = {"GND": 0, "+3V3": 1}
    return 0x20 + sum(levels[pins[pin]] << bit for bit, pin in enumerate(ADDRESS_PINS))


def test_every_expander_reads_the_squares_of_its_address() -> None:
    placed = {
        f"0x{address_of(reference):02x}": [
            nets_of(BOARD, reference)[pin].removeprefix("SQ_") for pin in INPUT_PINS
        ]
        for reference in EXPANDERS
    }
    assert placed == {
        address: squares
        for address, *squares in map(str.split, BANKS.strip().splitlines())
    }


@pytest.mark.parametrize("reference", EXPANDERS)
def test_supply_and_bus_of_every_expander(reference: str) -> None:
    pins = nets_of(BOARD, reference)
    assert [pins[pin] for pin in ("8", "16", "14", "15")] == [
        "GND",
        "+3V3",
        "I2C_SCL",
        "I2C_SDA",
    ]
    assert {pin for pin, net in pins.items() if net == OPEN} == {"13"}


def test_every_sensor_stands_on_the_square_that_names_its_net() -> None:
    for square, sensor in BOARD.sensors.items():
        # TI SLVSDC7H: 1 supply, 2 output, 3 ground.
        assert nets_of(BOARD, sensor.reference) == {
            "1": "+3V3",
            "2": f"SQ_{square}",
            "3": "GND",
        }
        assert square_under(sensor.placement) == square
    assert len({sensor.reference for sensor in BOARD.sensors.values()}) == 64


def test_nothing_else_touches_a_sense_line() -> None:
    """The sensor drives both levels: a pull-up only loads it, a second output fights it."""
    for square, sensor in BOARD.sensors.items():
        expander, pin = BOARD.sense_input(square)
        assert pins_on(BOARD, BoardNet(f"SQ_{square}")) == {
            f"{sensor.reference}.2",
            f"{expander.reference}.{pin}",
        }


def test_every_sensor_and_expander_has_its_capacitor() -> None:
    capacitors = (*BOARD.sensor_bypasses.values(), *BOARD.bank_bypasses.values())
    assert len({capacitor.reference for capacitor in capacitors}) == 64 + 8
    for capacitor in capacitors:
        assert nets_of(BOARD, capacitor.reference) == {"1": "+3V3", "2": "GND"}
        # TI SLVSDC7H, page 3: at least 0.1 uF at the sensor. Chosen for the expander.
        assert capacitor.capacitance_farads >= 100e-9


def test_every_capacitor_is_near_the_supply_pin_that_it_serves() -> None:
    # A part that is turned round has its supply pin at the far corner.
    pairs = [
        *(
            (BOARD.sensors[square].pin_position(HallSensorPin.SUPPLY), capacitor)
            for square, capacitor in BOARD.sensor_bypasses.items()
        ),
        *(
            (BOARD.sensor_banks[bank].pin_position(Tca9554Pin.SUPPLY), capacitor)
            for bank, capacitor in BOARD.bank_bypasses.items()
        ),
    ]
    for supply, capacitor in pairs:
        terminal = capacitor.pin_position(CapacitorPin.TERMINAL_A)
        gap_mm = dist((supply.x_mm, supply.y_mm), (terminal.x_mm, terminal.y_mm))
        assert gap_mm < 4.5, f"{capacitor.reference} is too far from its part"
