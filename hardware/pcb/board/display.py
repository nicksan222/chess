"""The cable connector of the screen and its touch panel, with the parts beside it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.placement import place_on_strip
from pcb.components.capacitors.capacitor_10_microfarad import Capacitor10Microfarad
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.components.connectors.display_connector_18_pin import DisplayConnector18Pin
from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
from pcb.components.resistors.resistor_10_kilohm import Resistor10Kilohm
from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
from pcb.components.tvs_diodes.touch_esd_array import TouchEsdArray
from shared.electronics.references import ComponentReference as Ref

if TYPE_CHECKING:
    from pcb.board.board import Board


def add_display(board: Board) -> None:
    _add_connector(board)
    _add_series_resistors(board)
    _add_backlight_pull_down(board)
    _add_touch_parts(board)


def _add_connector(board: Board) -> None:
    """The two reset lines get no pull-down: the module pulls them up with 4.7 kohm."""
    place_on_strip(
        board,
        DisplayConnector18Pin,
        Ref.DISPLAY_CONNECTOR,
        purpose="Cable of the 3.5 inch touchscreen",
        three_volts_three=BoardNet.THREE_VOLTS_THREE,
        backlight=BoardNet.LCD_BL_PWM,
        ground=BoardNet.GROUND,
        clock=BoardNet.LCD_SCLK_R,
        data_to_display=BoardNet.LCD_MOSI_R,
        data_from_display=BoardNet.LCD_MISO,
        data_or_command=BoardNet.LCD_DC,
        display_reset_n=BoardNet.LCD_RST_N,
        display_select_n=BoardNet.LCD_CS_N,
        touch_reset_n=BoardNet.TOUCH_RST_N,
        touch_clock=BoardNet.TOUCH_SCL,
        touch_data=BoardNet.TOUCH_SDA,
        touch_interrupt_n=BoardNet.TOUCH_INT_N,
    )
    place_on_strip(
        board,
        Capacitor10Microfarad,
        Ref.DISPLAY_SUPPLY,
        purpose="Supply capacitor of the screen",
        terminal_a=BoardNet.THREE_VOLTS_THREE,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor100Nanofarad,
        Ref.DISPLAY_BYPASS,
        purpose="Supply bypass of the screen",
        terminal_a=BoardNet.THREE_VOLTS_THREE,
        terminal_b=BoardNet.GROUND,
    )


def _add_series_resistors(board: Board) -> None:
    """At the Pi, so that its fast edges stay within the ratings of the screen."""
    place_on_strip(
        board,
        Resistor56Ohm,
        Ref.DISPLAY_CLOCK_SERIES,
        purpose="Series resistor of the screen clock",
        terminal_a=BoardNet.LCD_SCLK,
        terminal_b=BoardNet.LCD_SCLK_R,
    )
    place_on_strip(
        board,
        Resistor56Ohm,
        Ref.DISPLAY_DATA_SERIES,
        purpose="Series resistor of the screen data",
        terminal_a=BoardNet.LCD_MOSI,
        terminal_b=BoardNet.LCD_MOSI_R,
    )


def _add_backlight_pull_down(board: Board) -> None:
    """A substitute module pulls the line up, so it would light up while the Pi boots."""
    place_on_strip(
        board,
        Resistor1Kilohm,
        Ref.BACKLIGHT_PULL_DOWN,
        purpose="Keeps the backlight off until the Pi drives it",
        terminal_a=BoardNet.LCD_BL_PWM,
        terminal_b=BoardNet.GROUND,
    )


def _add_touch_parts(board: Board) -> None:
    """The touch bus needs its own pull-ups; its four lines reach a user's finger."""
    for reference, line in (
        (Ref.TOUCH_SDA_PULL_UP, BoardNet.TOUCH_SDA),
        (Ref.TOUCH_SCL_PULL_UP, BoardNet.TOUCH_SCL),
    ):
        place_on_strip(
            board,
            Resistor10Kilohm,
            reference,
            purpose="Pull-up of the touch bus",
            terminal_a=BoardNet.THREE_VOLTS_THREE,
            terminal_b=line,
        )
    place_on_strip(
        board,
        TouchEsdArray,
        Ref.TOUCH_ESD,
        purpose="Clamps static discharge on the touch lines",
        line_1=BoardNet.TOUCH_RST_N,
        line_2=BoardNet.TOUCH_SDA,
        line_3=BoardNet.TOUCH_SCL,
        line_4=BoardNet.TOUCH_INT_N,
        ground=BoardNet.GROUND,
        supply=BoardNet.THREE_VOLTS_THREE,
    )
