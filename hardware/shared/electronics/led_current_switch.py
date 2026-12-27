"""Shared TPS2553 pin semantics (LED supply switch).

Pinout from TI SLVS841, DBV package: 1 IN, 2 GND, 3 EN, 4 FAULT, 5 ILIM, 6 OUT. The
TPS2552 has the same pins with the enable the other way round.
"""

from enum import StrEnum

from shared.components import LED_CURRENT_SWITCH
from shared.electronics.base import ElectronicComponent


class LedCurrentSwitchPin(StrEnum):
    """SOT-23-6 pins by function."""

    INPUT = "1"
    GROUND = "2"
    ENABLE = "3"  # Active high.
    FAULT_N = "4"  # Open drain, active low.
    CURRENT_LIMIT = "5"
    OUTPUT = "6"


class LedCurrentSwitchComponent(ElectronicComponent[LedCurrentSwitchPin]):
    """Typed model of the LED supply switch."""

    pin_type = LedCurrentSwitchPin
    specs = (LED_CURRENT_SWITCH,)
