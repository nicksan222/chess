"""Shared pin semantics of the surge clamp at the USB-C input."""

from enum import StrEnum


class TvsDiodePin(StrEnum):
    """One-way surge clamp: turned around it would short the supply."""

    CATHODE = "1"  # To VBUS; the marked end.
    ANODE = "2"  # To ground.
