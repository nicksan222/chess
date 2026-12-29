"""Approved product: 33 ohm 0603 resistor, in the four fast lines that leave the Pi.

The Pi drives them at 3.3 V: LED clock and data to the LED buffer, and clock and data of
the screen. 33 ohm next to the header brings the driver close to the track impedance, so
the far end sees one clean edge. The data line of the screen has another 33 ohm where the
track meets the cable, which has almost twice its impedance.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_33 = part(
    "RES_33",
    "33 ohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-0733RL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C108661"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so, with none in stock.
        (Source(Distributor.LCSC, "C108661", 2_102_800),),
        ("UNI-ROYAL 0603WAF330JT5E (C23140): 1 % 0.1 W 0603",),
    ),
)
