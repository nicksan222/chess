"""Approved product: M3 x 8 button-head screw for the plate, the card hatch and the screen."""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

PLATE_SCREW = part(
    "PLATE_SCREW",
    "M3 x 8 button head screw, A2 stainless",
    "M3 x 8 ISO 7380-1",
    "any maker, to the standard",
    "ISO 7380-1 M3x8 A2",
    (5.7, 5.7, 9.65),
    sourcing=Sourcing(date(2026, 12, 24), Lifecycle.STANDARD, ()),
)

PLATE_SCREW_THREAD_DIAMETER_MM = 3.0
PLATE_SCREW_HEAD_DIAMETER_MM = 5.7
PLATE_SCREW_HEAD_HEIGHT_MM = 1.65
PLATE_SCREW_LENGTH_MM = 8.0
