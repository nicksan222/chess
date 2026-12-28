"""Approved product: shim rings that set the height of the glass.

Each post takes rings of 0.1, 0.2 and 0.5 mm, 1.0 mm in the nominal stack, until the
glass sits 0.0 to 0.2 mm below the plate.
"""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

SCREEN_SHIM = part(
    "SCREEN_SHIM",
    "Shim ring 3 x 6 mm, 0.1, 0.2 and 0.5 mm thick",
    "3 x 6 DIN 988",
    "any maker, to the standard",
    "DIN 988 3x6",
    (6.0, 6.0, 0.5),
    sourcing=Sourcing(date(2026, 12, 24), Lifecycle.STANDARD, ()),
)
