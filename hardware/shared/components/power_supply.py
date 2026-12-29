"""Approved product: Raspberry Pi 15 W USB-C supply.

5.1 V at the plug leaves room for the cable, the eFuse and the LED switch above the
LED buffer's 4.5 V minimum.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

POWER_SUPPLY = part(
    "POWER_SUPPLY",
    "5.1 V 3 A USB-C power supply",
    "external PSU",
    "Raspberry Pi Ltd",
    "SC0218",
    datasheet="https://datasheets.raspberrypi.com/power-supply/15w-usb-c-power-supply-product-brief.pdf",
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so, but does not stock it.
        (
            Source(Distributor.PISHOP_US, "1663", 1_710),
            Source(Distributor.ADAFRUIT, "4298", None),
        ),
        (
            "Raspberry Pi 27 W supply (SC1158): see `POWER_SUPPLY_27W`",
            "the same supply with another mains plug: it has another number",
        ),
    ),
)

POWER_SUPPLY_OUTPUT_VOLTS = 5.1
POWER_SUPPLY_RATED_AMPERES = 3.0
# Plug body behind the metal shell, width x height x length (assumed, see
# `UNVERIFIED_DIMENSIONS`).
USB_C_PLUG_BODY_MM = (12.0, 7.0, 19.0)
