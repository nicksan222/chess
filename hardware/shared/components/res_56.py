"""Approved product: 56 ohm 0603 resistor, in the fast lines to the LEDs and to the screen.

The SN74AHCT125 output (SCLS264R VOH/VOL slopes about 75/43 ohm) drives the first LED
link. 56 ohm in series keeps the first LED's inputs inside the SK9822 limit of -0.3 V to
VDD + 0.3 V at the edge-rate corners. The long data links at the left turns of the LED
chain use the same part.

It also stands where the clock and the data of the screen leave the Pi. The ribbon couples
the two, and with less at the Pi a change of the data pushes the clock back while it falls.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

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
            Source(Distributor.LCSC, "C126360", 90_900),
            Source(Distributor.DIGIKEY, "311-56.0HRCT-ND", 96_013),
        ),
        (
            "UNI-ROYAL 0603WAF560JT5E (C25196): 1 % 0.1 W 0603",
            "Panasonic ERJ-3EKF56R0V (C403282): 1 % 0.1 W 0603",
            "any 56 ohm 1 % 0603",
        ),
    ),
)
