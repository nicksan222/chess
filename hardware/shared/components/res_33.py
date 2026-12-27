"""Approved product: 33 ohm 0603 resistor, series resistor of the display and LED clock and data lines, at the Pi.

The Pi drives two fast 3.3 V clocks across the strip. 33 ohm next to the header brings
the driver close to the track impedance, so the far end sees one clean edge.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_33 = part(
    "RES_33",
    "33 ohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "UNI-ROYAL",
    "0603WAF330JT5E",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C23140"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C23140", 1_337_400),),
        (
            "Yageo RC0603FR-0733RL (C108661, 2,102,800 at LCSC), marked active: 1 % 0.1 W 0603",
        ),
    ),
)
