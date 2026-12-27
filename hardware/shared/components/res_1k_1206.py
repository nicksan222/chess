"""Approved product: 1 kohm 1206 resistor, load of the rocker contacts.

It draws about 4 mA through the closed rocker, which keeps the contacts clean, and pulls
the enable node down when the rocker opens.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_1206, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_1K_1206 = part(
    "RES_1K_1206",
    "1 kohm 1 % thick-film resistor",
    RESISTOR_1206.package,
    "UNI-ROYAL",
    "1206W4F1001T5E",
    RESISTOR_1206.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C4410"),
    envelope_mm=RESISTOR_1206.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C4410", 497_800),),
        (
            "Yageo RC1206FR-071KL (C131398, DigiKey 442,748), marked active: 1 % 0.25 W 1206",
            "any 1 kohm 1 % 1206",
        ),
    ),
)
