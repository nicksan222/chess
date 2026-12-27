"""The solder lands of packages with a row of pins on the left and one on the right.

The drawings of these packages give four sizes. Pin 1 is at the upper left; the numbers
run down the left row and back up the right one.
"""

from dataclasses import dataclass
from enum import StrEnum

from pcb.components.chip_land import COURTYARD_MARGIN_MM, SOLDER_MASK_MARGIN_MM
from pcb.harness import Courtyard, LandPattern, Pad, Point


@dataclass(frozen=True, slots=True)
class DualRowLand:
    """The sizes of a drawing's example land; ``row_distance_mm`` is between centres.

    A fine pitch leaves no mask between its pads unless ``mask_margin_mm`` is smaller.
    """

    pad_length_mm: float
    pad_width_mm: float
    row_distance_mm: float
    pin_pitch_mm: float
    mask_margin_mm: float = SOLDER_MASK_MARGIN_MM

    def pattern[Pin: StrEnum](self, pin_type: type[Pin]) -> LandPattern[Pin]:
        """One pad for each pin, in the order of the pin numbers."""
        pins = sorted(pin_type, key=int)
        if len(pins) % 2:
            raise ValueError("a package with two equal rows has an even number of pins")
        return LandPattern(
            pin_type,
            tuple(
                Pad(
                    pin,
                    self._position(index, len(pins) // 2),
                    self.pad_length_mm,
                    self.pad_width_mm,
                    solder_mask_margin_mm=self.mask_margin_mm,
                )
                for index, pin in enumerate(pins)
            ),
        )

    def courtyard(
        self, envelope_mm: tuple[float, float, float], *, pins: int
    ) -> Courtyard:
        """Room for the pads or the largest part, whichever reach further."""
        width, height, _ = envelope_mm
        rows_mm = (pins // 2 - 1) * self.pin_pitch_mm + self.pad_width_mm
        return Courtyard(
            max(width, self.row_distance_mm + self.pad_length_mm)
            + 2 * COURTYARD_MARGIN_MM,
            max(height, rows_mm) + 2 * COURTYARD_MARGIN_MM,
        )

    def _position(self, index: int, rows: int) -> Point:
        """Where the pad of the pin at this place in the numbering lies."""
        left = index < rows
        row = index if left else 2 * rows - 1 - index
        return Point(
            (-1 if left else 1) * self.row_distance_mm / 2,
            ((rows - 1) / 2 - row) * self.pin_pitch_mm,
        )
