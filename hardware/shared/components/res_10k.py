"""Approved product: 10 kohm 0603 resistor, pull-ups of the touch bus and the LED fault line, and pull-downs of the LED
buffer inputs.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import RESISTOR_0603, UNIROYAL_RESISTORS, lcsc_datasheet
from .spec import part

RES_10K = part(
    "RES_10K",
    "10 kohm 1 % thick-film resistor",
    RESISTOR_0603.package,
    "UNI-ROYAL",
    "0603WAF1002T5E",
    RESISTOR_0603.body_mm,
    lcsc_datasheet(UNIROYAL_RESISTORS, "C25804"),
    envelope_mm=RESISTOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (
            Source(Distributor.LCSC, "C25804", 12_653_300),
            Source(Distributor.HQONLINE, "RE0188032", 802_898),
        ),
        (
            "Yageo RC0603FR-0710KL (C98220, DigiKey 429,881), marked active: 1 % 0.1 W 0603",
            "any 10 kohm 1 % 0603",
        ),
    ),
)
