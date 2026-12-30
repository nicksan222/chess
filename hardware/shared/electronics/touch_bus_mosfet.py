"""Shared pin semantics of a BSS138 in SOT-23 (onsemi BSS138LT1/D, p5, style 21)."""

from enum import StrEnum


class TouchBusMosfetPin(StrEnum):
    """The gate is on 3.3 V; the source faces the Pi and the drain the 5 V of the screen."""

    GATE = "1"
    SOURCE = "2"
    DRAIN = "3"
