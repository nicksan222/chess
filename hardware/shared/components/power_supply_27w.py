"""Approved product: Raspberry Pi 27 W USB-C supply, the easier one to buy.

It offers the same 5.1 V and holds it better under load.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

POWER_SUPPLY_27W = part(
    "POWER_SUPPLY_27W",
    "5.1 V 5 A USB-C power supply",
    "external PSU",
    "Raspberry Pi Ltd",
    "SC1158",
    datasheet="https://datasheets.raspberrypi.com/power-supply/27w-usb-c-power-supply-product-brief.pdf",
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (
            Source(Distributor.DIGIKEY, "2648-SC1158-ND", 7_683),
            Source(Distributor.PISHOP_US, "1795-1", 1_867),
        ),
    ),
)
