"""Approved product: 220 ohm 1206 resistor, in series with the power rocker.

It limits the current if the rocker lead touches ground: 5.5 V across 220 ohm is 0.14 W.
The 1206 size may carry 0.25 W; 0805 stops at 0.125 W.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_1206, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_220_1206 = part(
    "RES_220_1206",
    "220 ohm 1 % thick-film resistor",
    RESISTOR_1206.package,
    "UNI-ROYAL",
    "1206W4F2200T5E",
    RESISTOR_1206.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C17957"),
    envelope_mm=RESISTOR_1206.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C17957", 60_100),),
        (
            "Yageo RC1206FR-07220RL (DigiKey 140,865), marked active: 1 % 0.25 W 1206",
            "any 220 ohm 1 % 0.25 W 1206",
        ),
    ),
)
