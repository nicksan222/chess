"""Approved product: 10 kohm 0603 resistor, pull-ups of the touch bus and the LED fault line, and pull-downs of the LED
buffer inputs.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_10K = part(
    "RES_10K",
    "10 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-0710KL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C98220"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(
                Distributor.LCSC,
                "C98220",
                6_606_400,
                LibraryTurn(0, date(2026, 12, 27)),
            ),
            Source(Distributor.DIGIKEY, "311-10.0KHRCT-ND", 429_881),
        ),
        (
            "UNI-ROYAL 0603WAF1002T5E (C25804): 1 % 0.1 W 0603",
            "any 10 kohm 1 % 0603",
        ),
    ),
)
