"""Approved product: Yageo 1 nF 0603 MLCC (eFuse overload timer and over-voltage filter).

1 nF on ITIMER lets a short overload pass before the eFuse trips (TI SLVSFC9C).
1 nF on the over-voltage divider ignores the spikes of a hot plug, which last some
microseconds. A larger one would let a runaway supply lift `+5V` above the limit of the Pi.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import CAPACITOR_0603, YAGEO_X7R_CAPACITORS, lcsc_datasheet
from .spec import part

CAP_1N = part(
    "CAP_1N",
    "1 nF 50 V X7R MLCC",
    CAPACITOR_0603.package,
    "Yageo",
    "CC0603KRX7R9BB102",
    CAPACITOR_0603.body_mm,
    lcsc_datasheet(YAGEO_X7R_CAPACITORS, "C100040"),
    envelope_mm=CAPACITOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(
                Distributor.LCSC, "C100040", 747_900, LibraryTurn(0, date(2026, 12, 27))
            ),
            Source(Distributor.DIGIKEY, "311-1080-1-ND", 506_623),
        ),
        (
            "Samsung CL10B102KB8NNNC (C1588, only 50 at LCSC; DigiKey 1,060,541), marked active: 1 nF 10 % 50 V X7R 0603",
            "any 1 nF X7R 50 V 0603",
        ),
    ),
)
