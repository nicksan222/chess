"""Pins of the MMBT3906 PNP transistor (onsemi MMBT3906LT1/D Rev. 11, case 318, style 6)."""

from enum import StrEnum


class PnpTransistorPin(StrEnum):
    """SOT-23 pins by function."""

    BASE = "1"
    EMITTER = "2"
    COLLECTOR = "3"
