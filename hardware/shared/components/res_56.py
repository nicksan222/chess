"""Approved product: 56 ohm 0603 resistor, in the fast lines to the LEDs and the display.

The SN74AHCT125 output (SCLS264R VOH/VOL slopes about 75/43 ohm) drives the first LED
link. 56 ohm in series keeps the first LED's inputs inside the SK9822 limit of -0.3 V to
VDD + 0.3 V at the edge-rate corners. The long data links at the left turns of the LED
chain and the display's clock and data at the Pi use the same part.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_56 = part(
    "RES_56",
    "56 ohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-0756RL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C126360"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(
                Distributor.LCSC, "C126360", 90_900, LibraryTurn(0, date(2026, 12, 27))
            ),
            Source(Distributor.DIGIKEY, "311-56.0HRCT-ND", 96_013),
        ),
        ("UNI-ROYAL 0603WAF560JT5E (C25196): 1 % 0.1 W 0603",),
    ),
)
