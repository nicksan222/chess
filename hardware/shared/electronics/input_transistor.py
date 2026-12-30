"""Pins of the P-channel MOSFET between the USB input and ``+5V``.

Diodes DS35416 Rev. 12-2, page 1: source 1 to 3, gate 4, drain 5 to 8. The body diode conducts from
drain to source, so the supply goes to the source.
"""

from enum import StrEnum


class InputTransistorPin(StrEnum):
    """SO-8 pins by function."""

    SOURCE_1 = "1"
    SOURCE_2 = "2"
    SOURCE_3 = "3"
    GATE = "4"
    DRAIN_5 = "5"
    DRAIN_6 = "6"
    DRAIN_7 = "7"
    DRAIN_8 = "8"
