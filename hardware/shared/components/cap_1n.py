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
        date(2026, 12, 24),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C1588", 1_512_556),),
        ("any 1 nF X7R 50 V 0603",),
    ),
)
