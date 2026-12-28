"""Compare a two-pad land on the native board with the table in the maker's drawing.

Used by the tests only. The sizes are measured from the finished pads, so they do not
depend on how the component files work out the pad positions.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from pcb.components.native_part import NativePad

type Span = tuple[float, float]


@dataclass(frozen=True, slots=True)
class DrawnLand:
    """A land as its drawing gives it, each size from smallest to largest, in mm."""

    gap: Span
    pad_length: Span
    pad_width: Span
    overall: Span

    def misfits(self, pads: Mapping[str, NativePad]) -> list[str]:
        """Name every size outside its range and every way the two pads do not match."""
        if set(pads) != {"1", "2"}:
            return [f"pads {', '.join(sorted(pads))}"]
        left, right = pads["1"], pads["2"]
        pitch = right.x_mm - left.x_mm
        half_lengths = (left.width_mm + right.width_mm) / 2
        found = [
            f"{name} {round(size, 4)}"
            for name, size, (smallest, largest) in (
                ("gap", pitch - half_lengths, self.gap),
                ("pad length", left.width_mm, self.pad_length),
                ("pad width", left.height_mm, self.pad_width),
                ("overall", pitch + half_lengths, self.overall),
            )
            if not smallest <= round(size, 4) <= largest
        ]
        if (left.width_mm, left.height_mm, left.shape) != (
            right.width_mm,
            right.height_mm,
            right.shape,
        ):
            found.append("pads differ")
        if left.x_mm > right.x_mm:
            found.append("pin 1 on the right")
        if left.x_mm != -right.x_mm or left.y_mm != 0 or right.y_mm != 0:
            found.append("off centre")
        return found
