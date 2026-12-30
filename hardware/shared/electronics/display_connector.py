"""Shared pin semantics of the 14 pins of the screen and of its ribbon.

The order is printed on the screen module (MSP3526, schematic of 2023-03-27). J5 repeats it,
because the ribbon joins pin 1 to pin 1.
"""

from enum import StrEnum

# The fastest clock that the board and the ribbon are made for: `pcb/board/tests/ribbon_test.py`.
# The controller of the screen alone allows 15.15 MHz.
DISPLAY_CLOCK_HZ_MAX = 9_000_000


class DisplayConnectorPin(StrEnum):
    """Pins by the signal that the screen module expects."""

    FIVE_VOLTS = "1"
    GROUND = "2"
    DISPLAY_SELECT_N = "3"
    DISPLAY_RESET_N = "4"
    DATA_OR_COMMAND = "5"
    DATA_TO_DISPLAY = "6"
    CLOCK = "7"
    BACKLIGHT = "8"
    DATA_FROM_DISPLAY = "9"
    TOUCH_CLOCK = "10"
    TOUCH_RESET_N = "11"
    TOUCH_DATA = "12"
    TOUCH_INTERRUPT_N = "13"
    CARD_SELECT_N = "14"  # The module pulls it up; leave open.
