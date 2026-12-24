"""Approved product: M2.5 x 6 screw into the Pi spacers, from both sides."""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

PI_SPACER_SCREW = part(
    "PI_SPACER_SCREW",
    "M2.5 x 6 pan head screw, A2 stainless",
    "M2.5 x 6 ISO 7045",
    "any maker, to the standard",
    "ISO 7045 M2.5x6 A2",
    (5.0, 5.0, 8.1),
    sourcing=Sourcing(date(2026, 12, 24), Lifecycle.STANDARD, ()),
)

PI_SPACER_SCREW_HEAD_DIAMETER_MM = 5.0
PI_SPACER_SCREW_HEAD_HEIGHT_MM = 2.1
