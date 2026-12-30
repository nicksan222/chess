"""The solder land of small three-pin parts in SOT-23: two pins on the left, one on the right.

onsemi MMBT3906LT1/D Rev. 11, case 318, "Soldering footprint": pads of 0.9 x 0.8 mm in two
rows 2.0 mm apart, pins 1 and 2 1.9 mm apart. The TLV431 and the BSS138 of onsemi have the
same case.
"""

from enum import StrEnum

from pcb.components.chip_land import COURTYARD_MARGIN_MM, SOLDER_MASK_MARGIN_MM
from pcb.harness import Courtyard, LandPattern, Pad, Point

PAD_LENGTH_MM, PAD_WIDTH_MM = 0.9, 0.8
COLUMN_X_MM, ROW_Y_MM = 1.0, 0.95


def sot_23_pattern[Pin: StrEnum](
    upper_left: Pin, lower_left: Pin, right: Pin
) -> LandPattern[Pin]:
    """The pads of pins 1, 2 and 3, in this order."""
    return LandPattern(
        type(upper_left),
        tuple(
            Pad(
                pin,
                Point(x_mm, y_mm),
                PAD_LENGTH_MM,
                PAD_WIDTH_MM,
                solder_mask_margin_mm=SOLDER_MASK_MARGIN_MM,
            )
            for pin, x_mm, y_mm in (
                (upper_left, -COLUMN_X_MM, ROW_Y_MM),
                (lower_left, -COLUMN_X_MM, -ROW_Y_MM),
                (right, COLUMN_X_MM, 0),
            )
        ),
    )


def sot_23_courtyard(envelope_mm: tuple[float, float, float]) -> Courtyard:
    """Room for the pads or the largest part, whichever reach further."""
    width_mm, length_mm, _ = envelope_mm
    copper_mm = (2 * COLUMN_X_MM + PAD_LENGTH_MM, 2 * ROW_Y_MM + PAD_WIDTH_MM)
    return Courtyard(
        max(width_mm, copper_mm[0]) + 2 * COURTYARD_MARGIN_MM,
        max(length_mm, copper_mm[1]) + 2 * COURTYARD_MARGIN_MM,
    )
