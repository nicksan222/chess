"""Approved product: 1 kohm 0603 resistor, in slow lines and at the inputs of the LED buffer.

As a pull-down it holds the backlight off until the firmware drives it. In the receive
line of the console it limits what a serial adapter can push into a Pi without a supply.
At the two inputs of the LED buffer it rounds the edges, so that they do not step back. In
the two lines that the screen drives it holds back what a running module can push into a Pi
without a supply.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_1K = part(
    "RES_1K",
    "1 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-071KL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C22548"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so, with none in stock.
        (Source(Distributor.LCSC, "C22548", 7_911_900),),
        (
            "UNI-ROYAL 0603WAF1001T5E (C21190): 1 % 0.1 W 0603",
            "Panasonic ERJ-3EKF1001V (C118155): 1 % 0.1 W 0603, marked active, 3,293,585 at DigiKey",
            "any 1 kohm 1 % 0603",
        ),
    ),
)
