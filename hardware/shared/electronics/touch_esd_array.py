"""Shared SRV05-4 pin semantics (optional protection of the four touch lines)."""

from enum import StrEnum


class TouchEsdArrayPin(StrEnum):
    """SOT-23-6 pins; the four lines are interchangeable."""

    LINE_1 = "1"
    GROUND = "2"
    LINE_2 = "3"
    LINE_3 = "4"
    SUPPLY = "5"
    LINE_4 = "6"
