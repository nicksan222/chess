"""Approved product: 27 kohm 0603 resistor, lower half of the low-supply divider."""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_27K = part(
    "RES_27K",
    "27 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-0727KL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C114614"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C114614", 442_600),
            Source(Distributor.DIGIKEY, "311-27.0KHRCT-ND", 314_123),
        ),
        (
            "UNI-ROYAL 0603WAF2702T5E (C22967): 1 % 0.1 W 0603",
            "any 27 kohm 1 % 0603",
        ),
    ),
)
