"""Approved product: 100 kohm 0603 resistor, LED enable pull-down and eFuse fault pull-up.

The pull-down keeps the LED rail off while the Pi boots or when the firmware stops.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_100K = part(
    "RES_100K",
    "100 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "UNI-ROYAL",
    "0603WAF1003T5E",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C25803"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C25803", 13_900_000),),
        ("any 100 kohm 1 % 0603",),
    ),
)
