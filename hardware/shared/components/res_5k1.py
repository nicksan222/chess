"""Approved product: 5.1 kohm 0603 resistor, USB-C sink resistor, one per CC pin.

The USB Type-C specification asks a sink for 5.1 kohm to ground on each CC pin. One
resistor shared by both pins does not work with every cable.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_5K1 = part(
    "RES_5K1",
    "5.1 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "UNI-ROYAL",
    "0603WAF5101T5E",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C23186"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C23186", 6_327_100),),
        (
            "Yageo RC0603FR-075K1L (C105580, DigiKey 1,104,801), marked active: 1 % 0.1 W 0603",
        ),
    ),
)
