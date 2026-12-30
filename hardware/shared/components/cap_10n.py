"""Approved product: Yageo 10 nF 0603 MLCC (ramp and rocker filter of the input switch).

From the gate to `+5V` it makes that voltage rise slowly, so the capacitors behind the switch
do not overload the supply. At the low-supply divider it hides a rocker that bounces.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import CAPACITOR_0603, YAGEO_X7R_CAPACITORS, lcsc_datasheet
from .spec import part

CAP_10N = part(
    "CAP_10N",
    "10 nF 50 V X7R MLCC",
    CAPACITOR_0603.package,
    "Yageo",
    "CC0603KRX7R9BB103",
    CAPACITOR_0603.body_mm,
    lcsc_datasheet(YAGEO_X7R_CAPACITORS, "C100042"),
    envelope_mm=CAPACITOR_0603.envelope_mm,
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C100042", 3_552_400),
            Source(Distributor.DIGIKEY, "311-1085-1-ND", 3_020_652),
        ),
        (
            "Fenghua 0603B103K500NT (C57112): 10 nF 10 % 50 V X7R 0603",
            "any 10 nF X7R 50 V 0603",
            "never 0603B103K500NT from DigiKey, which is another maker's part",
        ),
    ),
)
