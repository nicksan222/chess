"""Approved product: 47 kohm 0603 resistor, upper half of the eFuse enable divider.

It also limits the current into the enable pin when the rocker line is above the
eFuse's own supply.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_47K = part(
    "RES_47K",
    "47 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "UNI-ROYAL",
    "0603WAF4702T5E",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C25819"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C25819", 1_887_600),),
        (
            "Panasonic ERJ-3EKF4702V (C278626, DigiKey 466,288), marked active: 1 % 0.1 W 0603",
            "any 47 kohm 1 % 0603",
        ),
    ),
)
