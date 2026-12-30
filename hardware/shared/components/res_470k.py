"""Approved product: 470 kohm 0603 resistor, the share of `+5V` in the low-supply divider."""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_470K = part(
    "RES_470K",
    "470 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-07470KL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C114622"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C114622", 396_500),
            Source(Distributor.DIGIKEY, "311-470KHRCT-ND", 38_169),
        ),
        (
            "UNI-ROYAL 0603WAF4703T5E (C23178): 1 % 0.1 W 0603",
            "any 470 kohm 1 % 0603",
        ),
    ),
)
