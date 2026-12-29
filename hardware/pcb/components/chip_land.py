"""The solder lands of two-terminal chips: a pad under each end, a gap between them.

Makers give three sizes for such a land. Everything else about it, the pad positions and
the room it reserves, follows from those sizes, so it is worked out here once.
"""

import math
from dataclasses import dataclass
from enum import StrEnum

from pcb.harness import Courtyard, LandPattern, Pad, Point

# How far the solder mask stays back from a pad: PCBWay asks for 2 mil or more, and the
# drawings of the finest packages allow no more. Then the free space that an assembly line
# needs around a chip on every side.
SOLDER_MASK_MARGIN_MM = 0.05
COURTYARD_MARGIN_MM = 0.25


@dataclass(frozen=True, slots=True)
class ChipLand:
    """The sizes of a maker's recommended land; the length runs along the chip."""

    pad_length_mm: float
    pad_width_mm: float
    gap_mm: float

    def __post_init__(self) -> None:
        """Reject a size that was left out of the maker's table."""
        sizes = (self.pad_length_mm, self.pad_width_mm, self.gap_mm)
        if not all(math.isfinite(size) and size > 0 for size in sizes):
            raise ValueError("chip land sizes must be finite and positive")

    def pattern[Pin: StrEnum](self, left: Pin, right: Pin) -> LandPattern[Pin]:
        """The two pads, on the X axis at equal distances from the middle."""
        offset = (self.gap_mm + self.pad_length_mm) / 2
        return LandPattern(
            type(left),
            tuple(
                Pad(
                    pin,
                    Point(x_mm, 0),
                    self.pad_length_mm,
                    self.pad_width_mm,
                    solder_mask_margin_mm=SOLDER_MASK_MARGIN_MM,
                )
                for pin, x_mm in ((left, -offset), (right, offset))
            ),
        )

    def courtyard(self, envelope_mm: tuple[float, float, float]) -> Courtyard:
        """Room for the pads or the largest part, whichever reach further."""
        length, width, _ = envelope_mm
        copper_mm = self.gap_mm + 2 * self.pad_length_mm
        return Courtyard(
            max(length, copper_mm) + 2 * COURTYARD_MARGIN_MM,
            max(width, self.pad_width_mm) + 2 * COURTYARD_MARGIN_MM,
        )
