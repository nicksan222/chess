"""Approved product: Yageo 1 nF 0603 MLCC (over-voltage filter and backlight line).

On the over-voltage divider it hides spikes of a microsecond. A larger one would let a runaway
supply lift `+5V` above the limit of the Pi. On the backlight line it slows the edges down before
they reach the ribbon of the screen.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import CAPACITOR_0603, YAGEO_X7R_CAPACITORS, lcsc_datasheet
from .spec import part

CAP_1N = part(
    "CAP_1N",
    "1 nF 50 V X7R MLCC",
    CAPACITOR_0603.package,
    "Yageo",
    "CC0603KRX7R9BB102",
    CAPACITOR_0603.body_mm,
    lcsc_datasheet(YAGEO_X7R_CAPACITORS, "C100040"),
    envelope_mm=CAPACITOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C100040", 747_900),
            Source(Distributor.DIGIKEY, "311-1080-1-ND", 506_623),
        ),
        (
            "Samsung CL10B102KB8NNNC (C1588): 1 nF 10 % 50 V X7R 0603, marked active, only 50 at LCSC but 1,060,541 at DigiKey",
            "any 1 nF X7R 50 V 0603",
        ),
    ),
)
