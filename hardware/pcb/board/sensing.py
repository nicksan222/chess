"""Sixty-four Hall sensors and the eight expanders that read them."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet, square_net
from pcb.board.placement import board_placement
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.components.gpio_expanders.gpio_expander_8_bit import GpioExpander8Bit
from pcb.components.hall_sensors.hall_sensor import HallSensor
from pcb.harness import NoConnect
from shared import dimensions

if TYPE_CHECKING:
    from pcb.board.board import Board
    from shared.hall_banks import HallBank
    from shared.squares import BoardSquare

# The expander and its bypass capacitor, in the order of the shared bank table.
BANK_REFERENCES = (
    ("U1", "C3"),
    ("U2", "C4"),
    ("U3", "C5"),
    ("U4", "C6"),
    ("U70", "C136"),
    ("U71", "C137"),
    ("U72", "C138"),
    ("U73", "C139"),
)
SENSOR_BYPASS_NUMBER_OFFSET = 71

# From the middle of the expander to its bypass capacitor, beside the supply pin.
BANK_BYPASS_OFFSET_MM = (3.5, 6.3)


def add_sensing(board: Board) -> None:
    # Chain order, so that sensor and LED tables list the squares alike.
    squares = dimensions.BOARD_SQUARES.led_chain
    board.sensors = {square.name: _place_sensor(board, square) for square in squares}
    board.sensor_bypasses = {
        square.name: _place_sensor_bypass(board, square) for square in squares
    }
    board.sensor_banks = {}
    board.bank_bypasses = {}
    for bank, (reference, bypass_reference) in zip(
        dimensions.HALL_BANKS, BANK_REFERENCES, strict=True
    ):
        board.sensor_banks[bank.label] = _place_expander(board, bank, reference)
        board.bank_bypasses[bank.label] = _place_bank_bypass(
            board, bank, bypass_reference
        )


def _place_sensor(board: Board, square: BoardSquare) -> HallSensor:
    return board.place(
        HallSensor,
        reference=f"HS{square.sensor_number}",
        placement=board_placement(*square.hall_position_mm),
        purpose=f"Hall sensor of square {square.name}, low while a magnet is near",
        supply=BoardNet.THREE_VOLTS_THREE,
        active_low_output=square_net(square.position),
        ground=BoardNet.GROUND,
    )


def _place_sensor_bypass(board: Board, square: BoardSquare) -> Capacitor100Nanofarad:
    x, y = square.hall_position_mm
    right, up = dimensions.HALL_BYPASS_OFFSET_MM
    return board.place(
        Capacitor100Nanofarad,
        reference=f"C{SENSOR_BYPASS_NUMBER_OFFSET + square.sensor_number}",
        placement=board_placement(x + right, y + up),
        purpose=f"Supply bypass of the Hall sensor of {square.name}",
        terminal_a=BoardNet.THREE_VOLTS_THREE,
        terminal_b=BoardNet.GROUND,
    )


def _place_expander(board: Board, bank: HallBank, reference: str) -> GpioExpander8Bit:
    channels = tuple(square_net(square) for square in bank.members)
    straps = tuple(
        BoardNet.THREE_VOLTS_THREE if high else BoardNet.GROUND for high in bank.straps
    )
    return board.place(
        GpioExpander8Bit,
        reference=reference,
        placement=board_placement(*_expander_position_mm(bank)),
        purpose=f"Reads the Hall sensors {bank.label} over I2C",
        address_0=straps[0],
        address_1=straps[1],
        address_2=straps[2],
        p0=channels[0],
        p1=channels[1],
        p2=channels[2],
        p3=channels[3],
        p4=channels[4],
        p5=channels[5],
        p6=channels[6],
        p7=channels[7],
        ground=BoardNet.GROUND,
        supply=BoardNet.THREE_VOLTS_THREE,
        i2c_clock=BoardNet.I2C_SCL,
        i2c_data=BoardNet.I2C_SDA,
        interrupt=NoConnect("The Pi polls the expanders, so no interrupt is needed"),
    )


def _place_bank_bypass(
    board: Board, bank: HallBank, reference: str
) -> Capacitor100Nanofarad:
    x, y = _expander_position_mm(bank)
    right, up = BANK_BYPASS_OFFSET_MM
    return board.place(
        Capacitor100Nanofarad,
        reference=reference,
        placement=board_placement(x + right, y + up, 180),
        purpose=f"Supply bypass of the expander of {bank.label}",
        terminal_a=BoardNet.THREE_VOLTS_THREE,
        terminal_b=BoardNet.GROUND,
    )


def _expander_position_mm(bank: HallBank) -> tuple[float, float]:
    x, y = dimensions.EXPANDER_POSITIONS_BY_BANK_MM[bank.label]
    return x, y
