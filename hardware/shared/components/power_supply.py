"""Approved product: Raspberry Pi 15 W USB-C supply, with the plug of the country of delivery.

The number named here is the white one with the plug of the USA. The brief lists the others.
5.1 V at the plug leaves room for the cable, the input switch and the LED switch above the
LED buffer's 4.5 V minimum.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import HardToSwap, part

POWER_SUPPLY = part(
    "POWER_SUPPLY",
    "5.1 V 3 A USB-C power supply",
    "external PSU",
    "Raspberry Pi Ltd",
    "SC0445",
    datasheet="https://datasheets.raspberrypi.com/power-supply/15w-usb-c-power-supply-product-brief.pdf",
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,
        (
            Source(Distributor.DIGIKEY, "2648-SC0445-ND", 6_391),
            Source(Distributor.PISHOP_US, "1660", 826),
        ),
        (
            "Raspberry Pi SC0218, the same in black: PiShop.us 1663, 1,692 in stock",
            (
                "the same supply with another mains plug, white or black (Europe SC0444 or "
                "SC0217, United Kingdom SC0443 or SC0216, Australia, New Zealand and China "
                "SC0523 or SC0219, India SC0478 or SC0479)"
            ),
            (
                "Raspberry Pi 27 W supply SC1158 (lets more current through before it stops an "
                "overload): see `POWER_SUPPLY_27W`"
            ),
        ),
    ),
    hard_to_swap=HardToSwap(
        why="the checks need its 5.1 V, and a common charger gives 5.0 V",
        instead="take the 27 W supply of the same maker",
    ),
)

POWER_SUPPLY_OUTPUT_VOLTS = 5.1
POWER_SUPPLY_RATED_AMPERES = 3.0
# Plug body behind the metal shell, width x height x length (assumed, see
# `UNVERIFIED_DIMENSIONS`).
USB_C_PLUG_BODY_MM = (12.0, 7.0, 19.0)
