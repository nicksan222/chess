"""Approved product: 56 ohm 0603 resistor, LED data and clock source termination.

The SN74AHCT125 output (SCLS264R VOH/VOL slopes about 75/43 ohm) drives the first LED
link. 56 ohm in series keeps the first LED's inputs inside the SK9822 limit of -0.3 V to
VDD + 0.3 V at the edge-rate corners.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_56 = part(
    "RES_56",
    "56 ohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "UNI-ROYAL",
    "0603WAF560JT5E",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C25196"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C25196", 332_200),),
        (
            "Yageo RC0603FR-0756RL (C126360, DigiKey 96,013), marked active: 1 % 0.1 W 0603",
        ),
    ),
)
