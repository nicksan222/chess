"""Approved product: M3 x 8 socket-head screw that holds the board in the case.

ISO 4762 with its 3.0 mm head, because the heads also support the middle of the plate:
washer and head end 0.2 mm below it. A2 stainless is only weakly magnetic.
"""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

PCB_SCREW = part(
    "PCB_SCREW",
    "M3 x 8 socket head cap screw, A2 stainless",
    "M3 x 8 ISO 4762",
    "any maker, to the standard",
    "ISO 4762 M3x8 A2",
    (5.5, 5.5, 11.0),
    sourcing=Sourcing(date(2026, 12, 24), Lifecycle.STANDARD, ()),
)

PCB_SCREW_LENGTH_MM = 8.0
PCB_SCREW_HEAD_HEIGHT_MM = 3.0
PCB_SCREW_THREAD_DIAMETER_MM = 3.0
