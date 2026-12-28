"""Approved product: 1 kohm 1206 resistor, load of the rocker contacts.

It draws about 4 mA through the closed rocker, which keeps the contacts clean, and pulls
the enable node down when the rocker opens. At 5.5 V it turns 0.02 W into heat. A wrong
supply that puts 20 V on the plug makes that 0.27 W, just over its rating of 0.25 W, for as
long as the rocker stays closed.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_1206, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_1K_1206 = part(
    "RES_1K_1206",
    "1 kohm 1 % thick-film resistor",
    RESISTOR_1206.package,
    "Yageo",
    "RC1206FR-071KL",
    RESISTOR_1206.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C131398"),
    envelope_mm=RESISTOR_1206.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(
                Distributor.LCSC,
                "C131398",
                2_617_000,
                LibraryTurn(0, date(2026, 12, 27)),
            ),
            Source(Distributor.DIGIKEY, "311-1.00KFRCT-ND", 442_748),
        ),
        (
            "UNI-ROYAL 1206W4F1001T5E (C4410): 1 % 0.25 W 1206",
            "any 1 kohm 1 % 1206",
        ),
    ),
)
