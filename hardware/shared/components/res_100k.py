"""Approved product: 100 kohm 0603 resistor, pull-up of the eFuse's fault output."""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_100K = part(
    "RES_100K",
    "100 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-07100KL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C14675"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so, with none in stock.
        (
            Source(
                Distributor.LCSC,
                "C14675",
                8_491_200,
                LibraryTurn(0, date(2026, 12, 27)),
            ),
        ),
        (
            "UNI-ROYAL 0603WAF1003T5E (C25803): 1 % 0.1 W 0603",
            "Panasonic ERJ-3EKF1003V (C189597, DigiKey 121,344), marked active: 1 % 0.1 W 0603",
            "any 100 kohm 1 % 0603",
        ),
    ),
)
