"""Approved product: Samsung 10 uF 0805 MLCC (input switch output, LED switch, display supply).

Size from the Samsung MLCC catalogue: thickness code Y, 1.25 +-0.20 mm, body
2.00 +-0.20 x 1.25 +-0.20 mm.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

CAP_10U = part(
    "CAP_10U",
    "10 uF 25 V X5R MLCC",
    "0805 (2012 metric)",
    "Samsung Electro-Mechanics",
    "CL21A106KAYNNNE",
    (2.0, 1.25, 1.25),
    lcsc_datasheet("02336ea48ea44ca18c72517dd3cb7b47", "C15850"),
    envelope_mm=(2.2, 1.45, 1.45),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C15850", 1_999_980),
            Source(Distributor.DIGIKEY, "1276-CL21A106KAYNNNECT-ND", 61_786),
        ),
        (
            "Murata GRM21BR61E106KA73L (C84416): 10 uF 10 % 25 V X5R 0805",
            "Taiyo Yuden TMK212BBJ106KG-T (C386085): 10 uF 10 % 25 V X5R 0805",
            "any 10 uF X5R 25 V 0805",
        ),
    ),
)
