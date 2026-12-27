"""Approved product: 220 ohm 0805 resistor, in series with the power rocker.

It limits the current if the rocker lead touches ground: 5.5 V across 220 ohm is 0.14 W,
which asks for the 0805 size.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0805, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_220_0805 = part(
    "RES_220_0805",
    "220 ohm 1 % thick-film resistor",
    RESISTOR_0805.package,
    "UNI-ROYAL",
    "0805W8F2200T5E",
    RESISTOR_0805.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C17557"),
    envelope_mm=RESISTOR_0805.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C17557", 380_300),),
        (
            "Yageo RC0805FR-07220RL (C114519, DigiKey 190,405), marked active: 1 % 0.125 W 0805",
            "any 220 ohm 1 % 0805",
        ),
    ),
)
