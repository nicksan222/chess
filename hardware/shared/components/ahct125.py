"""Approved product: SN74AHCT125DR quad buffer (LED data and clock level shifter).

It runs from the switched LED rail, so it cannot drive the LEDs while they are off. Its
TTL inputs accept the Pi's 3.3 V levels down to a 4.5 V supply (TI SCLS264R).
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

AHCT125 = part(
    "AHCT125",
    "Quad 3.3 V to 5 V logic buffer",
    "SOIC-14 1.27 mm",
    "Texas Instruments",
    "SN74AHCT125DR",
    (8.7, 6.2, 1.75),
    "https://www.ti.com/lit/ds/symlink/sn74ahct125.pdf",
    envelope_mm=(6.2, 8.75, 1.75),
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (
            Source(Distributor.LCSC, "C155176", 6_976),
            Source(Distributor.DIGIKEY, "296-4652-1-ND", 4_998),
        ),
        (
            "onsemi MC74VHCT125ADR2G: the same pins and levels, 14,728 at DigiKey",
            "Diodes 74AHCT125S14-13 (C842299): the same pins and levels",
            "never a 74HCT125: its inputs would feed the LED rail while that is off",
        ),
    ),
)
