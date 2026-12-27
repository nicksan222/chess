"""Approved product: 13 kohm 0.1 % 0603 resistor, lower half of the over-voltage divider.

See `res_47k_precision.py` for the trip window.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, lcsc_datasheet
from .spec import part

RES_13K_PRECISION = part(
    "RES_13K_PRECISION",
    "13 kohm 0.1 % 25 ppm thin-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RT0603BRD0713KL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet("46d7760c582640714d605308a25a220a", "C861121"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so, with none in stock.
        (
            Source(
                Distributor.LCSC, "C861121", 20_920, LibraryTurn(0, date(2026, 12, 27))
            ),
        ),
        ("any 13 kohm 0.1 % 25 ppm thin film 0603",),
    ),
)
