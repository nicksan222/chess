"""Approved product: brass heat-set insert, one type for every M3 screw.

M3 x 5.7 mm, 4.6 mm outside, for a 4.0 mm hole with at least 1.6 mm of wall. Do not buy
the short M3S x 4.0 type by mistake.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

THREADED_INSERT = part(
    "THREADED_INSERT",
    "M3 x 5.7 brass heat-set threaded insert",
    "M3 x 5.7 for 4.0 mm hole",
    "ruthex",
    "GE-M3x57-001",
    (4.6, 4.6, 5.7),
    "https://www.3djake.com/ruthex/threaded-insert-m3-100-pieces",
    purchase_unit="bag of 100",
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (
            Source(Distributor.THREE_D_JAKE, "RUT-GE-M3x57-001", 402),
            Source(Distributor.RUTHEX, "GE-M3x57-001", None),
        ),
        (
            "CNC Kitchen M3 x 5.7 (TC-M3x5.7)",
            "any brass M3 heat-set insert, 5.7 mm long and 4.6 mm outside",
        ),
    ),
)

INSERT_HOLE_DIAMETER_MM = 4.0
INSERT_LENGTH_MM = 5.7
INSERT_MIN_WALL_MM = 1.6
