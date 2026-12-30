"""Approved product: Raspberry Pi 4 Model B, the reference computer.

Any memory size and any revision will do. The named one, with 2 GB, is an example.
The shapes of all six supported models live in `dimensions/raspberry_pi.py`.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import HardToSwap, part

RASPBERRY_PI = part(
    "RASPBERRY_PI",
    "Raspberry Pi 4 Model B, any memory size, any revision",
    "single-board computer",
    "Raspberry Pi Ltd",
    "SC0193(13)",
    datasheet="https://datasheets.raspberrypi.com/rpi4/raspberry-pi-4-datasheet.pdf",
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,
        (Source(Distributor.DIGIKEY, "2648-SC0193(13)-ND", 7_472),),
        (
            (
                "Raspberry Pi 4 Model B, any other memory size: DigiKey has 3 GB as SC2337, "
                "1,708 in stock, 4 GB as SC0194(9), 17,358, and 8 GB as SC0195(9), 15,875"
            ),
            "Raspberry Pi 3 Model B: DigiKey SC0022, 11,005 in stock",
            "Raspberry Pi 3 Model B+: PiShop.us 9001, 400 in stock",
            "Raspberry Pi Zero 2 WH: none found in stock",
            "Raspberry Pi 3 Model A+: none found in stock",
            (
                "Raspberry Pi 5 (untried on this board, only with a stick-on heat sink of at "
                "most 8 mm, not with the official Active Cooler, which does not fit)"
            ),
        ),
    ),
    hard_to_swap=HardToSwap(
        why="one maker builds computers with these holes and this header",
        instead="take another supported model, all of them fit the board",
    ),
)
