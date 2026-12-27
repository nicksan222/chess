"""Approved product: 47 kohm 0.1 % 0603 resistor, upper half of the over-voltage divider.

With 13 kohm below it the eFuse switches off at 5.445 to 5.660 V (calculated). The window
is too narrow for 1 % parts.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, lcsc_datasheet
from .spec import part

RES_47K_PRECISION = part(
    "RES_47K_PRECISION",
    "47 kohm 0.1 % 25 ppm thin-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RT0603BRD0747KL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet("46d7760c582640714d605308a25a220a", "C326725"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (
            Source(
                Distributor.LCSC, "C326725", 30_488, LibraryTurn(0, date(2026, 12, 27))
            ),
            Source(Distributor.DIGIKEY, "YAG1667CT-ND", 8_599),
        ),
        ("any 47 kohm 0.1 % 25 ppm thin film 0603",),
    ),
)
