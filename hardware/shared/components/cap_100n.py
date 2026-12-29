"""Approved product: Yageo 100 nF 0603 MLCC (bypass at every IC, sensor and LED)."""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import CAPACITOR_0603, YAGEO_X7R_CAPACITORS, lcsc_datasheet
from .spec import part

CAP_100N = part(
    "CAP_100N",
    "100 nF 50 V X7R MLCC",
    CAPACITOR_0603.package,
    "Yageo",
    "CC0603KRX7R9BB104",
    CAPACITOR_0603.body_mm,
    lcsc_datasheet(YAGEO_X7R_CAPACITORS, "C14663"),
    envelope_mm=CAPACITOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C14663", 4_000),
            Source(Distributor.DIGIKEY, "311-1344-1-ND", 9_470_714),
        ),
        (
            "Walsin 0603B104K500CT (C314282): 100 nF 10 % 50 V X7R 0603, marked active, 1,344,000 at LCSC and 4,767,218 at DigiKey",
            "any 100 nF X7R 50 V 0603",
        ),
    ),
)
