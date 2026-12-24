"""Shared TI TPS259470ARPW eFuse pin semantics (input protection).

TI SLVSFC9C Table 5-1 (RPW, top view): 1 EN/UVLO, 2 OVLO, 3 AUXOFF, 4 FLT, 5 IN, 6 OUT,
7 DVDT, 8 GND, 9 ILM, 10 ITIMER. Checked against the datasheet by
`tests/board/test_land_patterns.py`. The substitute TPS259474LRPW has other functions on
pins 3 and 4 (power good and its threshold). With pin 3 open and pin 4 on nothing but a
100 kohm pull-up both parts work on the same board.
"""

from enum import StrEnum

from shared.components import EFUSE
from shared.electronics.base import ElectronicComponent


class EfusePin(StrEnum):
    """TPS259470 (RPW, 10 pins) by function."""

    ENABLE_UVLO = "1"
    OVERVOLTAGE_LOCKOUT = "2"
    AUXILIARY_OFF = "3"  # Leave open.
    FAULT_N = "4"  # Open drain, active low.
    INPUT = "5"
    OUTPUT = "6"
    SLEW_RATE = "7"
    GROUND = "8"
    CURRENT_LIMIT = "9"
    OVERCURRENT_TIMER = "10"


class EfuseComponent(ElectronicComponent[EfusePin]):
    """Typed model of the input eFuse."""

    pin_type = EfusePin
    specs = (EFUSE,)
