"""Approved product: 18 kohm 0.1 % 0603 resistor, upper half of the over-voltage divider.

With 5.1 kohm below it the input switch opens at 5.53 to 5.71 V (calculated). The window is
too narrow for 1 % parts.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, lcsc_datasheet
from .spec import part

RES_18K_PRECISION = part(
    "RES_18K_PRECISION",
    "18 kohm 0.1 % 25 ppm thin-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RT0603BRD0718KL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet("46d7760c582640714d605308a25a220a", "C309650"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C309650", 32_820),),
        (
            "RESI PTFR0603B18K0P9 (C351675): 0.1 % 25 ppm 0.1 W 0603",
            "any 18 kohm 0.1 % 25 ppm thin film 0603",
        ),
    ),
)
