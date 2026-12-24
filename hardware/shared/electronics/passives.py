"""Shared semantics for passive and two-terminal components.

Role: pin enums and typed models for capacitors, resistors, the surge clamp and the
rocker, so assemblies connect `part.pin(ResistorPin.TERMINAL_A)` rather than bare
numbers. One model class covers every catalogue part of a kind (`specs`).
"""

from enum import StrEnum

from shared.components import (
    CAP_1N,
    CAP_4U7,
    CAP_10N,
    CAP_10U,
    CAP_100N,
    CAP_470U,
    POWER_SWITCH,
    RES_1K,
    RES_1K3,
    RES_1K_1206,
    RES_5K1,
    RES_10K,
    RES_13K_PRECISION,
    RES_24K,
    RES_33,
    RES_43K,
    RES_47K,
    RES_47K_PRECISION,
    RES_56,
    RES_100K,
    RES_220_0805,
    TVS_20V,
)
from shared.electronics.base import ElectronicComponent


class CapacitorPin(StrEnum):
    """Two terminals; for polarized parts pin 1 is the positive electrode, for supply decoupling pin 1 faces the rail."""

    SUPPLY_OR_ELECTRODE_A = "1"
    RETURN_OR_ELECTRODE_B = "2"


class CapacitorComponent(ElectronicComponent[CapacitorPin]):
    """Typed model of every capacitor in the catalogue."""

    pin_type = CapacitorPin
    specs = (CAP_1N, CAP_10N, CAP_100N, CAP_4U7, CAP_10U, CAP_470U)


class ResistorPin(StrEnum):
    """The two terminals of a resistor (symmetric)."""

    TERMINAL_A = "1"
    TERMINAL_B = "2"


class ResistorComponent(ElectronicComponent[ResistorPin]):
    """Typed model of every resistor in the catalogue."""

    pin_type = ResistorPin
    specs = (
        RES_33,
        RES_56,
        RES_220_0805,
        RES_1K,
        RES_1K_1206,
        RES_1K3,
        RES_5K1,
        RES_10K,
        RES_13K_PRECISION,
        RES_24K,
        RES_43K,
        RES_47K,
        RES_47K_PRECISION,
        RES_100K,
    )


class TvsDiodePin(StrEnum):
    """One-way surge clamp: turned around it would short the supply."""

    CATHODE = "1"  # To VBUS; the marked end.
    ANODE = "2"  # To ground.


class TvsDiodeComponent(ElectronicComponent[TvsDiodePin]):
    """Typed model of the USB-C input clamp."""

    pin_type = TvsDiodePin
    specs = (TVS_20V,)


class PowerSwitchPin(StrEnum):
    """SPST rocker: passes the USB supply on to the eFuse's enable network."""

    SUPPLY = "1"
    ENABLE = "2"


class PowerSwitchComponent(ElectronicComponent[PowerSwitchPin]):
    """Typed model of the rocker (off-board, on the rocker header's lead)."""

    pin_type = PowerSwitchPin
    specs = (POWER_SWITCH,)
