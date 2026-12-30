"""Approved product: Yageo 3.3 nF 0603 MLCC (two of them at the input switch).

One feeds the falling output of the low-supply comparator back to its input, so a trip lasts
long enough to discharge the wait capacitor. The other holds the gate at the supply while a
plug rings.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import CAPACITOR_0603, YAGEO_X7R_CAPACITORS, lcsc_datasheet
from .spec import part

CAP_3N3 = part(
    "CAP_3N3",
    "3.3 nF 50 V X7R MLCC",
    CAPACITOR_0603.package,
    "Yageo",
    "CC0603KRX7R9BB332",
    CAPACITOR_0603.body_mm,
    lcsc_datasheet(YAGEO_X7R_CAPACITORS, "C107088"),
    envelope_mm=CAPACITOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C107088", 142_600),
            Source(Distributor.DIGIKEY, "311-1082-1-ND", 171_265),
        ),
        (
            "Fenghua 0603B332K500NT (C92203): 3.3 nF 10 % 50 V X7R 0603",
            "any 3.3 nF X7R 50 V 0603",
        ),
    ),
)
