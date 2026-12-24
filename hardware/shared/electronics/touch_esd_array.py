"""Shared SRV05-4 pin semantics (optional protection of the four touch lines)."""

from enum import StrEnum

from shared.components import TOUCH_ESD_ARRAY
from shared.electronics.base import ElectronicComponent


class TouchEsdArrayPin(StrEnum):
    """SOT-23-6 pins; the four lines are interchangeable."""

    LINE_1 = "1"
    GROUND = "2"
    LINE_2 = "3"
    LINE_3 = "4"
    SUPPLY = "5"
    LINE_4 = "6"


class TouchEsdArrayComponent(ElectronicComponent[TouchEsdArrayPin]):
    """Typed model of the touch protection array."""

    pin_type = TouchEsdArrayPin
    specs = (TOUCH_ESD_ARRAY,)
