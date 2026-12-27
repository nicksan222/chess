"""Approved product: 1.30 kohm 0603 resistor, sets the eFuse current limit.

1.30 kohm gives 2.26 / 2.57 / 2.82 A (minimum / typical / maximum, calculated from TI
SLVSFC9C).
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_1K3 = part(
    "RES_1K3",
    "1.30 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-071K3L",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C125319"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(
                Distributor.LCSC, "C125319", 169_100, LibraryTurn(0, date(2026, 12, 27))
            ),
            Source(Distributor.DIGIKEY, "311-1.30KHRCT-ND", 177_356),
        ),
        ("UNI-ROYAL 0603WAF1301T5E (C22767)",),
    ),
)
