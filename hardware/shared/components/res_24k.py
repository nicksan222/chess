"""Approved product: 24 kohm 0603 resistor, lower half of the eFuse enable divider.

With the 47 kohm above it the rocker input turns the board on at 4.20 to 4.51 V and off
at 3.82 to 4.11 V (calculated).
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_24K = part(
    "RES_24K",
    "24 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "UNI-ROYAL",
    "0603WAF2402T5E",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C23352"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C23352", 221_800),),
        (
            "Yageo AC0603FR-0724KL (C144677, DigiKey 58,956), marked active: 1 % 0.1 W 0603",
            "any 24 kohm 1 % 0603",
        ),
    ),
)
