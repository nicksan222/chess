"""Shared TI DRV5032 pin semantics.

Role: pin names for the three-pin SOT-23 Hall sensor. The output is active-low and
push-pull: it drives both levels, so the expander pin it feeds must never become an
output. Pinout from TI SLVSDC7H (1 supply, 2 output, 3 ground).
"""

from enum import StrEnum

from shared.components import HALL_SENSOR
from shared.electronics.base import ElectronicComponent


class HallSensorPin(StrEnum):
    SUPPLY = "1"
    ACTIVE_LOW_OUTPUT = "2"
    GROUND = "3"


class HallSensorComponent(ElectronicComponent[HallSensorPin]):
    pin_type = HallSensorPin
    specs = (HALL_SENSOR,)
