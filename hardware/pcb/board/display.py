"""The header for the ribbon of the screen and its touch panel, with the parts beside it.

The ribbon has no key. The fuse and the resistors limit what a plug one pin off, or one the
wrong way round, does to the Pi and to this board (`signals/wrong_plug.py`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.placement import place_on_strip
from pcb.components.capacitors.capacitor_1_nanofarad import Capacitor1Nanofarad
from pcb.components.capacitors.capacitor_10_microfarad import Capacitor10Microfarad
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.components.connectors.display_header_14_pin import DisplayHeader14Pin
from pcb.components.fuses.screen_fuse import ScreenFuse
from pcb.components.resistors.resistor_1_kilohm import Resistor1Kilohm
from pcb.components.resistors.resistor_5_1_kilohm import Resistor5Point1Kilohm
from pcb.components.resistors.resistor_10_kilohm import Resistor10Kilohm
from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
from pcb.components.resistors.resistor_330_ohm import Resistor330Ohm
from pcb.components.transistors.touch_bus_mosfet import TouchBusMosfet
from pcb.components.tvs_diodes.touch_esd_array import TouchEsdArray
from pcb.harness import NoConnect
from shared.electronics.references import ComponentReference as Ref

if TYPE_CHECKING:
    from pcb.board.board import Board

CLAMPED_BY_ITSELF = NoConnect(
    "open, the array holds its lines below its own breakdown; the bus rests at 5 V"
)


def add_display(board: Board) -> None:
    _add_connector(board)
    _add_supply(board)
    _add_resistors_at_the_pi(board)
    _add_resistors_at_the_ribbon(board)
    _add_resting_levels(board)
    _add_touch_bus(board)


def _add_connector(board: Board) -> None:
    place_on_strip(
        board,
        DisplayHeader14Pin,
        Ref.DISPLAY_CONNECTOR,
        purpose="Ribbon of the 3.5 inch touchscreen",
        five_volts=BoardNet.SCREEN_5V,
        ground=BoardNet.GROUND,
        display_select_n=BoardNet.LCD_CS_N_CABLE,
        display_reset_n=BoardNet.LCD_RST_N_CABLE,
        data_or_command=BoardNet.LCD_DC_CABLE,
        data_to_display=BoardNet.LCD_MOSI_CABLE,
        clock=BoardNet.LCD_SCLK_CABLE,
        backlight=BoardNet.LCD_BL_PWM_CABLE,
        data_from_display=BoardNet.LCD_MISO_CABLE,
        touch_clock=BoardNet.TOUCH_SCL_5V,
        touch_reset_n=BoardNet.TOUCH_RST_N_CABLE,
        touch_data=BoardNet.TOUCH_SDA_5V,
        touch_interrupt_n=BoardNet.TOUCH_INT_N_CABLE,
    )


def _add_supply(board: Board) -> None:
    """The module makes its own 3.3 V from these 5 V and has only 100 nF on them."""
    place_on_strip(
        board,
        ScreenFuse,
        Ref.DISPLAY_FUSE,
        purpose="Limits what a wrongly plugged ribbon can draw",
        supply=BoardNet.FIVE_VOLTS,
        protected=BoardNet.SCREEN_5V,
    )
    place_on_strip(
        board,
        Capacitor10Microfarad,
        Ref.DISPLAY_SUPPLY,
        purpose="Supply capacitor of the screen",
        terminal_a=BoardNet.SCREEN_5V,
        terminal_b=BoardNet.GROUND,
    )
    place_on_strip(
        board,
        Capacitor100Nanofarad,
        Ref.DISPLAY_BYPASS,
        purpose="Supply bypass of the screen",
        terminal_a=BoardNet.SCREEN_5V,
        terminal_b=BoardNet.GROUND,
    )


def _add_resistors_at_the_pi(board: Board) -> None:
    """They end the waves that come back on the tracks of the two fast outputs."""
    for reference, purpose, near, far in (
        (
            Ref.DISPLAY_CLOCK_SERIES,
            "Series resistor of the screen clock, at the Pi",
            BoardNet.LCD_SCLK,
            BoardNet.LCD_SCLK_R,
        ),
        (
            Ref.DISPLAY_DATA_SERIES,
            "Series resistor of the screen data, at the Pi",
            BoardNet.LCD_MOSI,
            BoardNet.LCD_MOSI_R,
        ),
    ):
        place_on_strip(
            board,
            Resistor56Ohm,
            reference,
            purpose=purpose,
            terminal_a=near,
            terminal_b=far,
        )


def _add_resistors_at_the_ribbon(board: Board) -> None:
    """One in each line. Terminal A faces the chip that drives the line.

    They round the edges on the ribbon, which has a single ground wire (`signals/ribbon.py`),
    and limit the current into a chip without supply on either side. The backlight switches at
    any time, also while a picture is sent, so a capacitor slows its edges down further.
    """
    for constructor, reference, what, near, far in (
        (
            Resistor330Ohm,
            Ref.DISPLAY_CLOCK_CABLE_SERIES,
            "screen clock",
            BoardNet.LCD_SCLK_R,
            BoardNet.LCD_SCLK_CABLE,
        ),
        (
            Resistor330Ohm,
            Ref.DISPLAY_DATA_CABLE_SERIES,
            "screen data",
            BoardNet.LCD_MOSI_R,
            BoardNet.LCD_MOSI_CABLE,
        ),
        (
            Resistor330Ohm,
            Ref.DISPLAY_SELECT_SERIES,
            "screen chip select",
            BoardNet.LCD_CS_N,
            BoardNet.LCD_CS_N_CABLE,
        ),
        (
            Resistor330Ohm,
            Ref.DISPLAY_COMMAND_SERIES,
            "data or command line",
            BoardNet.LCD_DC,
            BoardNet.LCD_DC_CABLE,
        ),
        (
            Resistor330Ohm,
            Ref.DISPLAY_RESET_SERIES,
            "screen reset",
            BoardNet.LCD_RST_N,
            BoardNet.LCD_RST_N_CABLE,
        ),
        (
            Resistor330Ohm,
            Ref.BACKLIGHT_SERIES,
            "backlight line",
            BoardNet.LCD_BL_PWM,
            BoardNet.LCD_BL_PWM_CABLE,
        ),
        (
            Resistor330Ohm,
            Ref.TOUCH_SCL_SERIES,
            "touch bus clock",
            BoardNet.TOUCH_SCL,
            BoardNet.TOUCH_SCL_CABLE,
        ),
        (
            Resistor330Ohm,
            Ref.TOUCH_SDA_SERIES,
            "touch bus data",
            BoardNet.TOUCH_SDA,
            BoardNet.TOUCH_SDA_CABLE,
        ),
        (
            Resistor330Ohm,
            Ref.TOUCH_RESET_SERIES,
            "touch reset",
            BoardNet.TOUCH_RST_N,
            BoardNet.TOUCH_RST_N_CABLE,
        ),
        (
            Resistor1Kilohm,
            Ref.DISPLAY_ANSWER_SERIES,
            "data from the screen",
            BoardNet.LCD_MISO_CABLE,
            BoardNet.LCD_MISO,
        ),
        (
            Resistor1Kilohm,
            Ref.TOUCH_INTERRUPT_SERIES,
            "touch interrupt",
            BoardNet.TOUCH_INT_N_CABLE,
            BoardNet.TOUCH_INT_N,
        ),
    ):
        place_on_strip(
            board,
            constructor,
            reference,
            purpose=f"Series resistor of the {what}, at the ribbon",
            terminal_a=near,
            terminal_b=far,
        )
    place_on_strip(
        board,
        Capacitor1Nanofarad,
        Ref.BACKLIGHT_FILTER,
        purpose="Slows the edges of the backlight line down",
        terminal_a=BoardNet.LCD_BL_PWM_CABLE,
        terminal_b=BoardNet.GROUND,
    )


def _add_resting_levels(board: Board) -> None:
    """What the lines do until the firmware drives them.

    The module pulls its backlight on. Its reset inputs have no pull-up, while the Pi pulls both
    lines down, some models with only 18 kohm.
    """
    place_on_strip(
        board,
        Resistor1Kilohm,
        Ref.BACKLIGHT_PULL_DOWN,
        purpose="Keeps the backlight off until the Pi drives it",
        terminal_a=BoardNet.LCD_BL_PWM,
        terminal_b=BoardNet.GROUND,
    )
    for reference, line, purpose in (
        (Ref.DISPLAY_RESET_PULL_UP, BoardNet.LCD_RST_N, "Pull-up of the screen reset"),
        (Ref.TOUCH_RESET_PULL_UP, BoardNet.TOUCH_RST_N, "Pull-up of the touch reset"),
    ):
        place_on_strip(
            board,
            Resistor5Point1Kilohm,
            reference,
            purpose=purpose,
            terminal_a=BoardNet.THREE_VOLTS_THREE,
            terminal_b=line,
        )


def _add_touch_bus(board: Board) -> None:
    """The module pulls its side of the bus up to 5 V; here it needs pull-ups to 3.3 V.

    All four touch lines reach a user's finger, so they are clamped at the ribbon.
    """
    for pull_up, shifter, line, pi_side, screen_side in (
        (
            Ref.TOUCH_SDA_PULL_UP,
            Ref.TOUCH_SDA_SHIFTER,
            BoardNet.TOUCH_SDA,
            BoardNet.TOUCH_SDA_CABLE,
            BoardNet.TOUCH_SDA_5V,
        ),
        (
            Ref.TOUCH_SCL_PULL_UP,
            Ref.TOUCH_SCL_SHIFTER,
            BoardNet.TOUCH_SCL,
            BoardNet.TOUCH_SCL_CABLE,
            BoardNet.TOUCH_SCL_5V,
        ),
    ):
        place_on_strip(
            board,
            Resistor10Kilohm,
            pull_up,
            purpose="Pull-up of the touch bus",
            terminal_a=BoardNet.THREE_VOLTS_THREE,
            terminal_b=line,
        )
        place_on_strip(
            board,
            TouchBusMosfet,
            shifter,
            purpose="Keeps the 5 V of the screen's touch bus from the Pi",
            low_side_supply=BoardNet.THREE_VOLTS_THREE,
            low_side=pi_side,
            high_side=screen_side,
        )
    place_on_strip(
        board,
        TouchEsdArray,
        Ref.TOUCH_ESD,
        purpose="Clamps static discharge on the touch lines",
        line_1=BoardNet.TOUCH_SDA_5V,
        line_2=BoardNet.TOUCH_SCL_5V,
        line_3=BoardNet.TOUCH_RST_N_CABLE,
        line_4=BoardNet.TOUCH_INT_N_CABLE,
        ground=BoardNet.GROUND,
        supply=CLAMPED_BY_ITSELF,
    )
