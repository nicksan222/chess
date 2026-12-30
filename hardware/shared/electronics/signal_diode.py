"""Pins of the 1N4148W signal diode; the cathode is the marked end."""

from enum import StrEnum


class SignalDiodePin(StrEnum):
    """SOD-123 pins by function."""

    CATHODE = "1"
    ANODE = "2"
