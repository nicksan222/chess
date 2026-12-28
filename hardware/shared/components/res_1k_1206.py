"""Approved product: 1 kohm 1206 resistor, load of the rocker contacts.

It draws about 4 mA through the closed rocker, which keeps the contacts clean, and pulls
the enable node down when the rocker opens. At 5.5 V it turns 0.02 W into heat. A wrong
supply that puts 20 V on the plug makes that 0.27 W for as long as the rocker stays
closed. That is why it is the 0.5 W version: the ordinary 1206 may carry only 0.25 W.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_1206, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_1K_1206 = part(
    "RES_1K_1206",
    "1 kohm 1 % 0.5 W thick-film resistor",
    RESISTOR_1206.package,
    "Yageo",
    "RC1206FR-7W1KL",
    RESISTOR_1206.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C859155"),
    envelope_mm=RESISTOR_1206.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 28),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(
                Distributor.LCSC, "C859155", 30_950, LibraryTurn(0, date(2026, 12, 28))
            ),
            Source(Distributor.DIGIKEY, "13-RC1206FR-7W1KLCT-ND", 24_634),
        ),
        (
            "ROHM ESR18EZPF1001 (C2074262): 1 % 0.5 W 1206",
            "any 1 kohm 1 % 0.5 W 1206, not the RC1206FR-071KL: it may carry only 0.25 W",
        ),
    ),
)
