"""Approved product: 43 kohm 0603 resistor, sets the LED switch current limit.

43 kohm gives 0.547 / 0.607 / 0.676 A (minimum / typical / maximum, calculated from the
TPS2553 sheet): above the 0.398 A LED cap, and low enough that shorted LEDs plus a Pi at
its peak stay below the eFuse's minimum limit.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_43K = part(
    "RES_43K",
    "43 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "UNI-ROYAL",
    "0603WAF4302T5E",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C23172"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C23172", 116_600),),
        (
            "Yageo RC0603FR-0743KL (C137719, DigiKey 85,938), marked active: 1 % 0.1 W 0603",
            "any 43 kohm 1 % 0603",
        ),
    ),
)
