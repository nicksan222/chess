"""Approved product: Raspberry Pi 3 Model B, the reference computer.

The shapes of all five supported models live in `dimensions/raspberry_pi.py`.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

RASPBERRY_PI = part(
    "RASPBERRY_PI",
    "Raspberry Pi 3 Model B, 1 GB",
    "single-board computer",
    "Raspberry Pi Ltd",
    "SC0022",
    datasheet="https://mm.digikey.com/Volume0/opasdata/d220001/medias/docus/1026/Raspberrypi_PI_3_Model_B_Web.pdf",
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (
            Source(Distributor.DIGIKEY, "2648-SC0022-ND", 9_004),
            Source(Distributor.PISHOP_US, "Pi3B", 533),
        ),
        (
            "Raspberry Pi 4 Model B, 1 to 4 GB: the one with 2 GB is DigiKey SC0193(13), 9,778 in stock",
            "Raspberry Pi 3 Model B+",
            "Raspberry Pi Zero 2 WH",
            "Raspberry Pi 3 Model A+: none found in stock",
        ),
    ),
)
