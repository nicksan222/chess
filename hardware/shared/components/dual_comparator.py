"""Approved product: TI LM393BIDR dual comparator, which decides when the input switch opens.

TI SLCS005AH: 2 to 36 V, at most 4 mV of offset from -40 to 85 C, open-collector outputs that
sink at least 6 mA. SOIC-8 over the leads: 6.20 mm across, 5.00 mm along and 1.75 mm high.

ST DS0443 Rev. 17: the LM393A has the same pins, size, supply and offset, and sinks as much, but
from 0 to 70 C. Its larger input current lowers the lowest trip point of the board by 5 mV. The
LM393 without the A may have 9 mV of offset, like the one of onsemi.
`pcb/board/tests/input_switch_window_test.py` calculates with all three.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

DUAL_COMPARATOR = part(
    "DUAL_COMPARATOR",
    "Dual comparator, 36 V, open-collector outputs",
    "SOIC-8",
    "Texas Instruments",
    "LM393BIDR",
    (4.9, 3.9, 1.5),
    lcsc_datasheet("f0a6942f4c3c2007be216f12654629a8", "C2865059"),
    envelope_mm=(6.2, 5.0, 1.75),
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C2865059", 20_920),
            Source(Distributor.DIGIKEY, "296-LM393BIDRCT-ND", 46_697),
        ),
        (
            "ST LM393ADT (C136033): the same pins and offset, 39,835 at LCSC",
            (
                "onsemi LM393DR2G (C7955), only after the supply measured at most 5.3 V "
                "without load: one at the top of its tolerance, or a short at the LEDs, may restart "
                "the board, because of 9 mV of offset (docs/bring-up.md, supply-voltage)"
            ),
            (
                "ST LM393DT (C32901), only after the supply measured at most 5.3 V "
                "without load: one at the top of its tolerance, or a short at the LEDs, may restart "
                "the board, because of 9 mV of offset (docs/bring-up.md, supply-voltage)"
            ),
        ),
    ),
)
