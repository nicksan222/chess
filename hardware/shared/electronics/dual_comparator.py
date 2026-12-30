"""Pins of the LM393 dual comparator (TI SLCS005AH, table 4-1), the same at every maker."""

from enum import StrEnum


class DualComparatorPin(StrEnum):
    """SOIC-8 pins by function. An output pulls low while its plus input is the lower one."""

    OUTPUT_1 = "1"  # Open collector.
    MINUS_1 = "2"
    PLUS_1 = "3"
    GROUND = "4"
    PLUS_2 = "5"
    MINUS_2 = "6"
    OUTPUT_2 = "7"  # Open collector.
    SUPPLY = "8"
