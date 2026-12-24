"""Shared pin semantics of the 18-contact screen cable.

The order is the screen module's, from its VCC end. Contact 1 is the VCC end of our
connector too, whatever number its maker prints there: Hirose and HCTL count from
opposite ends, so the names decide and not the makers' numbers.
"""

from enum import StrEnum

from shared.components import DISPLAY_CONNECTOR
from shared.electronics.base import ElectronicComponent


class DisplayConnectorPin(StrEnum):
    """Cable contacts by the signal the screen expects."""

    THREE_VOLTS_THREE = "1"
    BACKLIGHT = "2"
    GROUND = "3"
    CLOCK = "4"
    DATA_TO_DISPLAY = "5"
    DATA_FROM_DISPLAY = "6"
    DATA_OR_COMMAND = "7"
    DISPLAY_RESET_N = "8"
    DISPLAY_SELECT_N = "9"
    CARD_SELECT_N = "10"  # The module pulls it up; leave open.
    UNUSED_11 = "11"
    TOUCH_RESET_N = "12"  # Not connected in the DFR0669 substitute.
    TOUCH_CLOCK = "13"
    TOUCH_DATA = "14"
    TOUCH_INTERRUPT_N = "15"
    UNUSED_16 = "16"
    UNUSED_17 = "17"
    UNUSED_18 = "18"


class DisplayConnectorComponent(ElectronicComponent[DisplayConnectorPin]):
    """Typed model of the screen cable connector."""

    pin_type = DisplayConnectorPin
    specs = (DISPLAY_CONNECTOR,)
