"""The switched LED supply, and the 5 V buffer between the Pi and the first LED."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import UNUSED, BoardNet
from pcb.board.placement import place_on_strip
from pcb.components.capacitors.capacitor_10_microfarad import Capacitor10Microfarad
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.components.capacitors.polarized_capacitor_470_microfarad import (
    PolarizedCapacitor470Microfarad,
)
from pcb.components.level_shifters.logic_level_shifter_4_channel import (
    LogicLevelShifter4Channel,
)
from pcb.components.power.led_current_switch import LedCurrentSwitch
from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
from pcb.components.resistors.resistor_10_kilohm import Resistor10Kilohm
from pcb.components.resistors.resistor_33_ohm import Resistor33Ohm
from pcb.components.resistors.resistor_43_kilohm import Resistor43Kilohm
from pcb.components.resistors.resistor_47_kilohm import Resistor47Kilohm
from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
from shared.electronics.references import ComponentReference as Ref

if TYPE_CHECKING:
    from pcb.board.board import Board


def add_led_rail(board: Board) -> None:
    _add_switch(board)
    _add_switch_control(board)
    _add_rail_capacitors(board)
    _add_buffer(board)
    _add_series_resistors(board)
    _add_pull_downs(board)


def _add_switch(board: Board) -> None:
    """It limits a short at the LEDs to what the supply can give, so the Pi keeps running."""
    place_on_strip(
        board,
        LedCurrentSwitch,
        Ref.LED_SWITCH,
        purpose="Switches LED_5V and limits its current",
        input=BoardNet.FIVE_VOLTS,
        ground=BoardNet.GROUND,
        enable=BoardNet.LED_SWITCH_EN,
        fault_n=BoardNet.LED_FAULT_N,
        current_limit=BoardNet.LED_SWITCH_ILIM,
        output=BoardNet.LED_5V,
    )
    place_on_strip(
        board,
        Resistor43Kilohm,
        Ref.LED_SWITCH_LIMIT,
        purpose="Sets the current limit of the LED switch",
        terminal_a=BoardNet.LED_SWITCH_ILIM,
        terminal_b=BoardNet.GROUND,
    )


def _add_switch_control(board: Board) -> None:
    """The LEDs stay off until the Pi asks for them, also while it boots or restarts."""
    place_on_strip(
        board,
        Resistor1Kilohm,
        Ref.LED_ENABLE_SERIES,
        purpose="Series resistor of the LED enable line",
        terminal_a=BoardNet.LED_EN,
        terminal_b=BoardNet.LED_SWITCH_EN,
    )
    place_on_strip(
        board,
        Resistor47Kilohm,
        Ref.LED_ENABLE_PULL_DOWN,
        purpose="Keeps the LEDs off until the Pi drives the line",
        terminal_a=BoardNet.LED_SWITCH_EN,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Resistor10Kilohm,
        Ref.LED_FAULT_PULL_UP,
        purpose="Pull-up of the LED switch's fault output",
        terminal_a=BoardNet.THREE_VOLTS_THREE,
        terminal_b=BoardNet.LED_FAULT_N,
    )


def _add_rail_capacitors(board: Board) -> None:
    for reference, rail, purpose in (
        (
            Ref.LED_SWITCH_INPUT,
            BoardNet.FIVE_VOLTS,
            "Input capacitor of the LED switch",
        ),
        (Ref.LED_SWITCH_OUTPUT, BoardNet.LED_5V, "Output capacitor of the LED switch"),
    ):
        place_on_strip(
            board,
            Capacitor10Microfarad,
            reference,
            purpose=purpose,
            terminal_a=rail,
            terminal_b=BoardNet.GROUND,
        )
    place_on_strip(
        board,
        PolarizedCapacitor470Microfarad,
        Ref.LED_BULK,
        purpose="Bulk capacitor of LED_5V",
        positive=BoardNet.LED_5V,
        negative=BoardNet.GROUND,
    )


def _add_buffer(board: Board) -> None:
    """Runs from LED_5V, so it never drives an LED that has no supply.

    Two channels are unused: their inputs are grounded and their enables, active low, tied
    to the supply.
    """
    place_on_strip(
        board,
        LogicLevelShifter4Channel,
        Ref.LED_LEVEL_SHIFTER,
        purpose="Raises LED data and clock from 3.3 V to 5 V",
        buffer_1_output_enable=BoardNet.GROUND,
        buffer_1_input=BoardNet.LED_DATA_IN,
        buffer_1_output=BoardNet.LED_DATA_BUF,
        buffer_2_output_enable=BoardNet.GROUND,
        buffer_2_input=BoardNet.LED_CLK_IN,
        buffer_2_output=BoardNet.LED_CLK_BUF,
        ground=BoardNet.GROUND,
        buffer_3_output=UNUSED,
        buffer_3_input=BoardNet.GROUND,
        buffer_3_output_enable=BoardNet.LED_5V,
        buffer_4_output=UNUSED,
        buffer_4_input=BoardNet.GROUND,
        buffer_4_output_enable=BoardNet.LED_5V,
        supply=BoardNet.LED_5V,
    )
    place_on_strip(
        board,
        Capacitor100Nanofarad,
        Ref.LED_LEVEL_SHIFTER_BYPASS,
        purpose="Supply bypass of the LED buffer",
        terminal_a=BoardNet.LED_5V,
        terminal_b=BoardNet.GROUND,
    )


def _add_series_resistors(board: Board) -> None:
    """One at each driver, the Pi and the buffer, and one in front of each buffer input.

    `signals/clock_edges.py` shows what each of them does.
    """
    for constructor, reference, purpose, source, line in (
        (
            Resistor33Ohm,
            Ref.LED_DATA_HOST_SERIES,
            "Series resistor of the LED data at the Pi",
            BoardNet.LED_DATA,
            BoardNet.LED_DATA_R,
        ),
        (
            Resistor33Ohm,
            Ref.LED_CLOCK_HOST_SERIES,
            "Series resistor of the LED clock at the Pi",
            BoardNet.LED_CLK,
            BoardNet.LED_CLK_R,
        ),
        (
            Resistor1Kilohm,
            Ref.LED_DATA_BUFFER_SERIES,
            "Smooths the LED data in front of the buffer",
            BoardNet.LED_DATA_R,
            BoardNet.LED_DATA_IN,
        ),
        (
            Resistor1Kilohm,
            Ref.LED_CLOCK_BUFFER_SERIES,
            "Smooths the LED clock in front of the buffer",
            BoardNet.LED_CLK_R,
            BoardNet.LED_CLK_IN,
        ),
        (
            Resistor56Ohm,
            Ref.LED_DATA_TERMINATION,
            "Series resistor of the LED data at the buffer",
            BoardNet.LED_DATA_BUF,
            BoardNet.LED_DATA_5V,
        ),
        (
            Resistor56Ohm,
            Ref.LED_CLOCK_TERMINATION,
            "Series resistor of the LED clock at the buffer",
            BoardNet.LED_CLK_BUF,
            BoardNet.LED_CLK_5V,
        ),
    ):
        place_on_strip(
            board,
            constructor,
            reference,
            purpose=purpose,
            terminal_a=source,
            terminal_b=line,
        )


def _add_pull_downs(board: Board) -> None:
    """Without its supply the buffer lets go of the first LED."""
    for reference, line in (
        (Ref.LED_DATA_PULL_DOWN, BoardNet.LED_DATA_5V),
        (Ref.LED_CLOCK_PULL_DOWN, BoardNet.LED_CLK_5V),
    ):
        place_on_strip(
            board,
            Resistor10Kilohm,
            reference,
            purpose="Holds an input of the first LED low while the buffer is off",
            terminal_a=line,
            terminal_b=BoardNet.GROUND,
        )
