"""Approved product: the Pi's microSD card, bought by specification.

Any genuine 32 GB or larger, Class 10, endurance-grade card will do; the named one is
an example. Endurance grade matters because the board is switched off by its rocker.
"""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

MICRO_SD = part(
    "MICRO_SD",
    "32 GB or larger Class 10 high-endurance microSD card",
    "microSD",
    "SanDisk or any genuine maker",
    "SDSQQNR-032G-GN6IA",
    datasheet="https://documents.sandisk.com/content/dam/asset-library/en_us/assets/public/sandisk/product/memory-cards/high-endurance-uhs-i-microsd/data-sheet-high-endurance-uhs-i-microsd.pdf",
    sourcing=Sourcing(
        date(2026, 12, 24), Lifecycle.STANDARD, (), ("Samsung PRO Endurance 64 GB",)
    ),
)

MICRO_SD_CAPACITY_GIGABYTES = 32
