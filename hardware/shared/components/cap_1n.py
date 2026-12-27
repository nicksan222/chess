"""Approved product: Samsung 1 nF 0603 MLCC (eFuse overload timer).

1 nF on ITIMER lets a short overload pass before the eFuse trips (TI SLVSFC9C).
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import CAPACITOR_0603, lcsc_datasheet
from .spec import part

CAP_1N = part(
    "CAP_1N",
    "1 nF 50 V X7R MLCC",
    CAPACITOR_0603.package,
    "Samsung Electro-Mechanics",
    "CL10B102KB8NNNC",
    CAPACITOR_0603.body_mm,
    lcsc_datasheet("02336ea48ea44ca18c72517dd3cb7b47", "C1588"),
    envelope_mm=CAPACITOR_0603.envelope_mm,
    sourcing=Sourcing(
        # LCSC's number is the one of 24 December. On 27 December its page showed 50
        # pieces, five times what ten boards take: see to this part before an order.
        date(2026, 12, 24),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C1588", 1_512_556),
            Source(Distributor.DIGIKEY, "1276-1018-1-ND", 1_060_541),
        ),
        (
            "Yageo CC0603KRX7R9BB102 (C100040, 747,900 at LCSC), marked active: 1 nF 10 % 50 V X7R 0603",
            "any 1 nF X7R 50 V 0603",
        ),
    ),
)
