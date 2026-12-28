"""Approved product: M2.5 x 20 screw that holds the screen from below."""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

SCREEN_SCREW = part(
    "SCREEN_SCREW",
    "M2.5 x 20 socket head cap screw, A2 stainless",
    "M2.5 x 20 ISO 4762",
    "any maker, to the standard",
    "ISO 4762 M2.5x20 A2",
    (4.5, 4.5, 22.5),
    sourcing=Sourcing(date(2026, 12, 24), Lifecycle.STANDARD, ()),
)

SCREEN_SCREW_THREAD_DIAMETER_MM = 2.5
SCREEN_SCREW_LENGTH_MM = 20.0
SCREEN_SCREW_HEAD_HEIGHT_MM = 2.5
