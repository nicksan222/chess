"""Silkscreen marks that belong to a package and move with every placed copy.

An assembler reads the reference to find a part, the dot to find pin 1 and the
plus sign to turn a polarised capacitor. A diode is marked with the dot: its
cathode is pin 1 by convention, and a plus sign would be misread as its anode.
Ink must stay off solder, so everything here keeps clear of the mask openings.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from .point import Point

if TYPE_CHECKING:
    from .pad import Pad

# The smallest text and line the board house prints legibly.
TEXT_HEIGHT_MM = 1.0
STROKE_MM = 0.15
# A name that is only drawn, not printed. Four letters fit into the frame of an 0603 part.
DRAWN_NAME_HEIGHT_MM = 0.7
DRAWN_NAME_STROKE_MM = 0.1
PIN_ONE_DIAMETER_MM = 0.5
POLARITY_SPAN_MM = 1.0
# Printing can shift by this much against the solder mask.
SILK_CLEARANCE_MM = 0.15

type Stroke = tuple[Point, Point]
type _Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class PackageMarkings:
    """Where a package shows its identity, in the coordinates of its drawing.

    ``pin_one`` is the centre of a dot, ``polarity`` the centre of a plus sign at
    the positive terminal and ``reference_at`` the centre of the reference text.
    ``body_outline`` draws the body, interrupted at the pads. Without a
    ``reference_at`` the reference stays on the assembly drawing layer.
    """

    pin_one: Point | None = None
    polarity: Point | None = None
    reference_at: Point | None = None
    body_outline: bool = False

    def require_clear_of[Pin: StrEnum](self, pads: tuple[Pad[Pin], ...]) -> None:
        """Reject a mark printed over a solder land of its own package."""
        for name, center, size in (
            ("pin 1 mark", self.pin_one, PIN_ONE_DIAMETER_MM),
            ("polarity mark", self.polarity, POLARITY_SPAN_MM + STROKE_MM),
        ):
            if center is None:
                continue
            for pad in pads:
                left, bottom, right, top = _keep_clear(pad, size / 2)
                if left < center.x_mm < right and bottom < center.y_mm < top:
                    raise ValueError(f"{name} lies on pad {pad.physical_number}")


def body_outline[Pin: StrEnum](
    body_mm: tuple[float, float], pads: tuple[Pad[Pin], ...]
) -> tuple[Stroke, ...]:
    """The body rectangle as strokes just outside it, with a gap at each pad."""
    gap = SILK_CLEARANCE_MM + STROKE_MM / 2
    x, y = body_mm[0] / 2 + gap, body_mm[1] / 2 + gap
    corners = (Point(-x, y), Point(x, y), Point(x, -y), Point(-x, -y))
    boxes = tuple(_keep_clear(pad, STROKE_MM / 2) for pad in pads)
    return tuple(
        stroke
        for start, end in zip(corners, (*corners[1:], corners[0]), strict=True)
        for stroke in _visible_parts(start, end, boxes)
    )


def _keep_clear[Pin: StrEnum](pad: Pad[Pin], reach_mm: float) -> _Box:
    """The box around a mask opening that ink reaching this far must not enter."""
    margin = (pad.solder_mask_margin_mm or 0.0) + SILK_CLEARANCE_MM + reach_mm
    outline = (
        Point(-pad.width_mm / 2, -pad.height_mm / 2),
        Point(pad.width_mm / 2, pad.height_mm / 2),
        *pad.polygon,
    )
    return (
        pad.center.x_mm + min(point.x_mm for point in outline) - margin,
        pad.center.y_mm + min(point.y_mm for point in outline) - margin,
        pad.center.x_mm + max(point.x_mm for point in outline) + margin,
        pad.center.y_mm + max(point.y_mm for point in outline) + margin,
    )


def _visible_parts(start: Point, end: Point, boxes: tuple[_Box, ...]) -> list[Stroke]:
    """What is left of a horizontal or vertical stroke outside every box.

    Parts keep the drawing direction, so an uninterrupted outline stays a closed
    loop. A part no longer than the line is wide would print as a stray dot.
    """
    horizontal = start.y_mm == end.y_mm
    across = start.y_mm if horizontal else start.x_mm
    first, last = (start.x_mm, end.x_mm) if horizontal else (start.y_mm, end.y_mm)
    low, high = min(first, last), max(first, last)
    hidden = sorted(
        (left, right) if horizontal else (bottom, top)
        for left, bottom, right, top in boxes
        if (bottom < across < top if horizontal else left < across < right)
    )
    visible: list[tuple[float, float]] = []
    for hidden_from, hidden_to in (*hidden, (high, high)):
        if min(hidden_from, high) - low > STROKE_MM:
            visible.append((low, min(hidden_from, high)))
        low = max(low, hidden_to)

    def at(along: float) -> Point:
        return Point(along, across) if horizontal else Point(across, along)

    if first < last:
        return [(at(a), at(b)) for a, b in visible]
    return [(at(b), at(a)) for a, b in reversed(visible)]
