"""Approved product: Raspberry Pi 27 W USB-C supply, with the plug of the country of delivery.

It offers the same 5.1 V and holds it better under load. It is made for 5 A where the 15 W supply
is made for 3 A. Its brief of October 2023 names no protection against an overload and no current
at which it would stop one, so whatever the board itself does not limit can reach 5 A and more.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import HardToSwap, part

POWER_SUPPLY_27W = part(
    "POWER_SUPPLY_27W",
    "5.1 V 5 A USB-C power supply",
    "external PSU",
    "Raspberry Pi Ltd",
    "SC1158",
    datasheet="https://datasheets.raspberrypi.com/power-supply/27w-usb-c-power-supply-product-brief.pdf",
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,
        (
            Source(Distributor.DIGIKEY, "2648-SC1158-ND", 7_548),
            Source(Distributor.PISHOP_US, "1795-1", 1_516),
        ),
        ("the same supply with another mains plug: it has another number",),
    ),
    hard_to_swap=HardToSwap(
        why="the checks need its 5.1 V, and a common charger gives 5.0 V",
        instead="take the 15 W supply of the same maker",
    ),
)
