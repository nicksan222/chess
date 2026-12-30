"""Approved product: 330 ohm 0603 resistor, in the lines from the Pi to the screen.

If the ribbon sits one pin off, the module pushes up to 5 V back into these lines. 330 ohm
keep that below the 16 mA that one pin of a Raspberry Pi may carry.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_330 = part(
    "RES_330",
    "330 ohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-07330RL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C105881"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C105881", 6_770_500),
            Source(Distributor.DIGIKEY, "311-330HRCT-ND", 1_077_931),
        ),
        (
            "UNI-ROYAL 0603WAF3300T5E (C23138): 1 % 0.1 W 0603",
            "any 330 ohm 1 % 0603",
        ),
    ),
)
