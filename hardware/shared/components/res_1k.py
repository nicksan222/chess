"""Approved product: 1 kohm 0603 resistor, LED enable series resistor and backlight pull-down.

The pull-down holds the backlight off until the firmware drives it.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_1K = part(
    "RES_1K",
    "1 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "UNI-ROYAL",
    "0603WAF1001T5E",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C21190"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C21190", 23_300_000),),
        ("any 1 kohm 1 % 0603, for example C22548",),
    ),
)
