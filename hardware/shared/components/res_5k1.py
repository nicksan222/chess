"""Approved product: 5.1 kohm 0603 resistor, at the USB-C plug and at the resets of the screen.

The USB Type-C specification asks a sink for 5.1 kohm to ground on each CC pin. One
resistor shared by both pins does not work with every cable.

Two more hold the reset lines of the screen high until the firmware runs. The Pi pulls these
lines down with as little as 18 kohm, against which 10 kohm would not reach a high level.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_5K1 = part(
    "RES_5K1",
    "5.1 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-075K1L",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C105580"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C105580", 4_257_600),
            Source(Distributor.DIGIKEY, "311-5.10KHRCT-ND", 1_104_801),
        ),
        (
            "UNI-ROYAL 0603WAF5101T5E (C23186): 1 % 0.1 W 0603",
            "Panasonic ERJ-3EKF5101V (C123727): 1 % 0.1 W 0603",
            "any 5.1 kohm 1 % 0603",
        ),
    ),
)
