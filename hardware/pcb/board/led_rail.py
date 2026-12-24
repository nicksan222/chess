"""The switched LED supply and the 5 V buffer that drives the chain."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import UNUSED, BoardNet
from pcb.board.placement import place_on_strip
from pcb.components.capacitors.capacitor_10_nanofarad import Capacitor10Nanofarad
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.components.connectors.test_point import TestPoint
from pcb.components.level_shifters.logic_level_shifter_4_channel import (
    LogicLevelShifter4Channel,
)
from pcb.components.logic_gates.led_enable_logic_gate import LedEnableLogicGate
from pcb.components.mosfets.led_power_mosfet import LedPowerMosfet
from pcb.components.mosfets.led_switch_driver_mosfet import LedSwitchDriverMosfet
from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
from pcb.components.resistors.resistor_10_kilohm import Resistor10Kilohm
from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
from pcb.components.resistors.resistor_100_kilohm import Resistor100Kilohm

if TYPE_CHECKING:
    from pcb.board.board import Board


def add_led_rail(board: Board) -> None:
    _add_switch(board)
    _add_buffer(board)


def _add_switch(board: Board) -> None:
    """Switch LED_5V slowly from the +5V rail, and release the buffer after it."""
    place_on_strip(
        board,
        Capacitor10Nanofarad,
        "C145",
        purpose="Q1 gate-to-drain ramp capacitor",
        terminal_a=BoardNet.LED_SW_GATE,
        terminal_b=BoardNet.LED_5V,
    )
    place_on_strip(
        board,
        Capacitor100Nanofarad,
        "C146",
        purpose="U75 decoupling capacitor",
        terminal_a=BoardNet.FIVE_VOLTS,
        terminal_b=BoardNet.GROUND,
    )
    board.led_power_switch = place_on_strip(
        board,
        LedPowerMosfet,
        "Q1",
        purpose="LED rail switch, +5V to LED_5V",
        source=BoardNet.FIVE_VOLTS,
        gate=BoardNet.LED_SW_GATE,
        drain=BoardNet.LED_5V,
    )
    place_on_strip(
        board,
        LedSwitchDriverMosfet,
        "Q2",
        purpose="LED_EN inverter driving the LED switch gate and buffer enables",
        gate=BoardNet.LED_EN_GATE,
        source=BoardNet.GROUND,
        drain=BoardNet.LED_EN_N,
    )
    place_on_strip(
        board,
        Resistor1Kilohm,
        "R13",
        purpose="LED_EN series to Q2 gate",
        terminal_a=BoardNet.LED_EN,
        terminal_b=BoardNet.LED_EN_GATE,
    )
    place_on_strip(
        board,
        Resistor100Kilohm,
        "R14",
        purpose="Q2 gate pull-down (LED rail off)",
        terminal_a=BoardNet.LED_EN_GATE,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor10Kilohm,
        "R15",
        purpose="LED_EN_N pull-up",
        terminal_a=BoardNet.LED_EN_N,
        terminal_b=BoardNet.FIVE_VOLTS,
    )
    place_on_strip(
        board,
        Resistor100Kilohm,
        "R16",
        purpose="Q1 gate drive (turn-on ramp)",
        terminal_a=BoardNet.LED_EN_N,
        terminal_b=BoardNet.LED_SW_GATE,
    )
    place_on_strip(
        board,
        LedEnableLogicGate,
        "U75",
        purpose="LED_OE_N = Schmitt(Q1 gate) OR LED_EN_N: buffer on only once LED_5V is up",
        input_1=BoardNet.LED_EN_N,
        ground=BoardNet.GROUND,
        input_0=BoardNet.FIVE_VOLTS,
        output=BoardNet.LED_OE_N,
        supply=BoardNet.FIVE_VOLTS,
        input_2=BoardNet.LED_SW_GATE,
    )


def _add_buffer(board: Board) -> None:
    """Raise the Pi's SPI signals to 5 V; pull-downs hold the chain while it is off."""
    place_on_strip(
        board,
        Capacitor100Nanofarad,
        "C7",
        purpose="Buffer decoupling capacitor",
        terminal_a=BoardNet.FIVE_VOLTS,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor10Kilohm,
        "R17",
        purpose="LED_DATA_5V pull-down while the buffer is Hi-Z",
        terminal_a=BoardNet.LED_DATA_5V,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor10Kilohm,
        "R18",
        purpose="LED_CLK_5V pull-down while the buffer is Hi-Z",
        terminal_a=BoardNet.LED_CLK_5V,
        terminal_b=BoardNet.GROUND,
    )
    board.led_data_termination = place_on_strip(
        board,
        Resistor56Ohm,
        "R9",
        purpose="LED data source termination",
        terminal_a=BoardNet.LED_DATA_5V,
        terminal_b=BoardNet.LED_DATA_BUF,
    )
    place_on_strip(
        board,
        TestPoint,
        "TP3",
        purpose="Buffered LED data test point",
        probe=BoardNet.LED_DATA_5V,
    )
    place_on_strip(
        board,
        TestPoint,
        "TP4",
        purpose="Buffered LED clock test point",
        probe=BoardNet.LED_CLK_5V,
    )
    board.led_buffer = place_on_strip(
        board,
        LogicLevelShifter4Channel,
        "U5",
        purpose="Quad 5 V buffer accepts 3.3 V SPI clock and data",
        buffer_1_output_enable=BoardNet.LED_OE_N,
        buffer_1_input=BoardNet.SPI_DATA_3V3,
        buffer_1_output=BoardNet.LED_DATA_BUF,
        buffer_2_output_enable=BoardNet.LED_OE_N,
        buffer_2_input=BoardNet.SPI_CLK_3V3,
        buffer_2_output=BoardNet.LED_CLK_5V,
        ground=BoardNet.GROUND,
        buffer_3_output=UNUSED,
        buffer_3_input=BoardNet.GROUND,
        buffer_3_output_enable=BoardNet.FIVE_VOLTS,
        buffer_4_output=UNUSED,
        buffer_4_input=BoardNet.GROUND,
        buffer_4_output_enable=BoardNet.FIVE_VOLTS,
        supply=BoardNet.FIVE_VOLTS,
    )
