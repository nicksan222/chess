"""Approved product: M2.5 washer under every screen screw."""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

SCREEN_WASHER = part(
    "SCREEN_WASHER",
    "M2.5 flat washer 6 x 0.5 mm, A2 stainless",
    "M2.5 ISO 7089",
    "any maker, to the standard",
    "ISO 7089 M2.5 A2",
    (6.0, 6.0, 0.5),
    sourcing=Sourcing(date(2026, 12, 24), Lifecycle.STANDARD, ()),
)

SCREEN_WASHER_DIAMETER_MM = 6.0
SCREEN_WASHER_THICKNESS_MM = 0.5
