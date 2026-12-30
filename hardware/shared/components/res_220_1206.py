"""Approved product: 220 ohm 1206 resistor, in series with the power rocker.

It limits the current if the rocker lead touches ground: 5.5 V across 220 ohm is 0.14 W.
The 1206 size may carry 0.25 W; 0805 stops at 0.125 W. Two more limit short pulses at the
input switch: one in the supply of the comparators, one that empties the wait capacitor.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_1206, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_220_1206 = part(
    "RES_220_1206",
    "220 ohm 1 % 0.25 W thick-film resistor",
    RESISTOR_1206.package,
    "Yageo",
    "RC1206FR-07220RL",
    RESISTOR_1206.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C137353"),
    envelope_mm=RESISTOR_1206.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C137353", 282_000),
            Source(Distributor.DIGIKEY, "311-220FRCT-ND", 140_865),
        ),
        (
            "UNI-ROYAL 1206W4F2200T5E (C17957): 1 % 0.25 W 1206",
            "any 220 ohm 1 % 0.25 W 1206",
        ),
    ),
)
