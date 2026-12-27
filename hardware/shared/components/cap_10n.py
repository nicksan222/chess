"""Approved product: Fenghua 10 nF 0603 MLCC (eFuse slew rate and over-voltage filter).

10 nF on dVdt limits the start-up current into `+5V` to 0.12 A typical (TI SLVSFC9C).
10 nF on the over-voltage divider ignores the microsecond spikes of a hot plug.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import CAPACITOR_0603, lcsc_datasheet
from .spec import part

CAP_10N = part(
    "CAP_10N",
    "10 nF 50 V X7R MLCC",
    CAPACITOR_0603.package,
    "Fenghua",
    "0603B103K500NT",
    CAPACITOR_0603.body_mm,
    lcsc_datasheet("09fe2daf22580a99fa7fea93ccb20fb7", "C57112"),
    envelope_mm=CAPACITOR_0603.envelope_mm,
    sourcing=Sourcing(
        # DigiKey sells another maker's part, Knowles Novacap, under the same number.
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C57112", 1_049_200),),
        (
            "Yageo CC0603KRX7R9BB103 (C100042, DigiKey 3,020,652), marked active: 10 nF 10 % 50 V X7R 0603",
            "any 10 nF X7R 50 V 0603",
        ),
    ),
)
