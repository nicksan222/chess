"""Approved product: ready-made lead from the rocker to the board.

Two 0.187 inch push-on sockets to one JST XH 2-pin plug, so nothing is crimped.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

ROCKER_LEAD = part(
    "ROCKER_LEAD",
    "Quick-connect wire pair 0.187 in to JST XH 2-pin, 212 mm",
    "wire pair",
    "Adafruit",
    "3835",
    datasheet="https://www.adafruit.com/product/3835",
    purchase_unit="bag of 10 pairs",
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so, with one bag left.
        (
            Source(Distributor.ADAFRUIT, "3835", None),
            # At its supplier, 3 to 16 working days.
            Source(Distributor.LITTLE_BIRD, "AF-3835", 96),
        ),
        ("two wires soldered to the rocker tabs",),
    ),
)

ROCKER_LEAD_LENGTH_MM = 212.0
