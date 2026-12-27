"""Approved product: 47 kohm 0603 resistor, in the eFuse enable divider and at the LED switch.

In the divider it also limits the current into the enable pin when the rocker line is
above the eFuse's own supply. At the LED switch it pulls the enable line down, so the LEDs
stay dark while the Pi boots or when the firmware stops.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, YAGEO_RC_RESISTORS, lcsc_datasheet
from .spec import part

RES_47K = part(
    "RES_47K",
    "47 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "Yageo",
    "RC0603FR-0747KL",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(YAGEO_RC_RESISTORS, "C105579"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so, with none in stock.
        (
            Source(
                Distributor.LCSC,
                "C105579",
                9_995_200,
                LibraryTurn(0, date(2026, 12, 27)),
            ),
        ),
        (
            "UNI-ROYAL 0603WAF4702T5E (C25819): 1 % 0.1 W 0603",
            "Panasonic ERJ-3EKF4702V (C278626, DigiKey 466,288), marked active: 1 % 0.1 W 0603",
            "any 47 kohm 1 % 0603",
        ),
    ),
)
