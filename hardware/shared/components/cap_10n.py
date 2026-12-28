"""Approved product: Yageo 10 nF 0603 MLCC (eFuse slew rate and over-voltage filter).

10 nF on dVdt limits the start-up current into `+5V` to 0.12 A typical (TI SLVSFC9C).
10 nF on the over-voltage divider ignores the microsecond spikes of a hot plug.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import CAPACITOR_0603, YAGEO_X7R_CAPACITORS, lcsc_datasheet
from .spec import part

CAP_10N = part(
    "CAP_10N",
    "10 nF 50 V X7R MLCC",
    CAPACITOR_0603.package,
    "Yageo",
    "CC0603KRX7R9BB103",
    CAPACITOR_0603.body_mm,
    lcsc_datasheet(YAGEO_X7R_CAPACITORS, "C100042"),
    envelope_mm=CAPACITOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(
                Distributor.LCSC,
                "C100042",
                3_552_400,
                LibraryTurn(0, date(2026, 12, 27)),
            ),
            Source(Distributor.DIGIKEY, "311-1085-1-ND", 3_020_652),
        ),
        (
            "Fenghua 0603B103K500NT (C57112): 10 nF 10 % 50 V X7R 0603; DigiKey sells another maker's part under this number",
            "any 10 nF X7R 50 V 0603",
        ),
    ),
)
