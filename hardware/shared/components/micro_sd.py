"""Approved product: the Pi's microSD card, bought by specification.

Any genuine card of 32 GB or more and Class 10 will do. The named one is the example that is
easy to buy, from the maker of the Pi. Its brief of October 2024 promises no endurance. The board
is switched off by its rocker, so a card of an endurance grade is the safer choice.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

MICRO_SD = part(
    "MICRO_SD",
    "Class 10 microSD card, 32 GB or more",
    "microSD",
    "Raspberry Pi Ltd or any genuine maker",
    "SC1629",
    datasheet="https://datasheets.raspberrypi.com/sd-card/sd-card-product-brief.pdf",
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.STANDARD,
        (Source(Distributor.DIGIKEY, "2648-SC1629-ND", 5_603),),
        (
            "Kingston High-Endurance SDCE/32GB or SDCE/64GB: 267 of the smaller at DigiKey",
            "Samsung PRO Endurance 64 GB",
            "SanDisk High Endurance SDSQQNR-032G-GN6IA",
        ),
    ),
)
