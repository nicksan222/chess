"""Approved product: SRV05-4 four-line ESD array for the touch lines.

The footprint is always placed; fitting the part is optional and decided on the
prototype. SOT-23-6: 3.00 mm at most in both directions, 1.3 mm high with its standoff.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

TOUCH_ESD_ARRAY = part(
    "TOUCH_ESD_ARRAY",
    "4-line 5 V ESD protection array",
    "SOT-23-6",
    "R+O",
    "SRV05-4",
    (2.9, 1.6, 1.1),
    lcsc_datasheet("1c8725e4ffeaa7a7e8f53faf60864635", "C7420376"),
    envelope_mm=(3.0, 3.0, 1.3),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C7420376", 480_020),),
        ("ProTek SRV05-4-P-T7 (C85364, HQonline 45,480), marked active",),
    ),
)
