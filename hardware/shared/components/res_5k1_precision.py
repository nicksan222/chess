"""Approved product: 5.1 kohm 0.1 % 0603 resistor, lower half of the over-voltage divider.

See `RES_18K_PRECISION`. The two resistors of the USB-C contacts need no such tolerance.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, lcsc_datasheet
from .spec import part

RES_5K1_PRECISION = part(
    "RES_5K1_PRECISION",
    "5.1 kohm 0.1 % 25 ppm thin-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RT0603BRD075K1L",
    RESISTOR_0603.body_mm,
    lcsc_datasheet("46d7760c582640714d605308a25a220a", "C122969"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C122969", 158_080),),
        (
            "RESI PTFR0603B5K10P9 (C328432): 0.1 % 25 ppm 0.1 W 0603",
            "any 5.1 kohm 0.1 % 25 ppm thin film 0603",
        ),
    ),
)
