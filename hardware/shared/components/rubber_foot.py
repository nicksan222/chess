"""Approved product: 3M SJ-5003 self-adhesive foot.

Order "SJ-5003 (BLACK)", not the plain "SJ5003" listing.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

RUBBER_FOOT = part(
    "RUBBER_FOOT",
    "Self-adhesive rubber foot 11.18 x 5.0 mm, black",
    "bumper 11.18 x 5.0 mm",
    "3M",
    "SJ-5003 (BLACK)",
    (11.18, 11.18, 5.0),
    "https://static.rapidonline.com/pdf/49-4707.pdf",
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (Source(Distributor.DIGIKEY, "SJ5003-0-ND", 139_440),),
        (
            "Essentra RBS-2BK: 11.1 x 5.1 mm",
            "any 11 x 5 mm self-adhesive rubber foot",
        ),
    ),
)

RUBBER_FOOT_DIAMETER_MM = 11.18
RUBBER_FOOT_HEIGHT_MM = 5.0
