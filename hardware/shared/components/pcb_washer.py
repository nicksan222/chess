"""Approved product: wide M3 washer under every board screw.

9 mm across, so it still bears on the board when the screw sits at the edge of its
4.2 mm hole.
"""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

PCB_WASHER = part(
    "PCB_WASHER",
    "M3 wide washer 9 x 0.8 mm, A2 stainless",
    "M3 DIN 9021",
    "any maker, to the standard",
    "DIN 9021 M3 A2",
    (9.0, 9.0, 0.8),
    sourcing=Sourcing(date(2026, 12, 24), Lifecycle.STANDARD, ()),
)

PCB_WASHER_DIAMETER_MM = 9.0
PCB_WASHER_HOLE_DIAMETER_MM = 3.2
PCB_WASHER_THICKNESS_MM = 0.8
