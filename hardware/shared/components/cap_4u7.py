"""Approved product: Samsung 4.7 uF 0805 MLCC (USB-C input).

USB allows a sink at most 10 uF directly on VBUS, so the large capacitors sit behind the
eFuse. Size from the Samsung MLCC catalogue: thickness code Q, 1.25 +-0.15 mm, body
2.00 +-0.15 x 1.25 +-0.15 mm.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

CAP_4U7 = part(
    "CAP_4U7",
    "4.7 uF 25 V X5R MLCC",
    "0805 (2012 metric)",
    "Samsung Electro-Mechanics",
    "CL21A475KAQNNNE",
    (2.0, 1.25, 1.25),
    lcsc_datasheet("02336ea48ea44ca18c72517dd3cb7b47", "C1779"),
    envelope_mm=(2.15, 1.4, 1.4),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so, with none in stock.
        (
            Source(
                Distributor.LCSC, "C1779", 979_820, LibraryTurn(0, date(2026, 12, 27))
            ),
        ),
        (
            "TDK C2012X5R1E475K125AB (DigiKey 1,057,880), marked active: 4.7 uF 10 % 25 V X5R 0805, up to 1.45 mm high, not found at LCSC",
            "any 4.7 uF X5R 25 V 0805",
        ),
    ),
)
