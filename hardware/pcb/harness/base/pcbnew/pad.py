"""Typed declarations for solderable copper lands in a component package.

Pads are package-local geometry, not board coordinates: their centre is an
offset from the component centre, and all dimensions are millimetres. The
renderer adds the component placement and converts the result to KiCad's
native units.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from enum import StrEnum
from numbers import Real
from typing import cast

from .point import Point
from .region import enclosed_area


class PadKind(StrEnum):
    """Choose surface-mount copper or a hole through the board.

    Surface-mount parts solder onto copper on one board face. Through-hole
    parts have leads through drilled holes and copper lands around the holes,
    or plastic pegs in unplated holes without any copper.
    This choice determines the KiCad pad attribute and copper-layer set; it
    does not describe whether the component body is on the top or bottom side.
    """

    SURFACE = "surface"
    THROUGH_HOLE = "through_hole"


class PadShape(StrEnum):
    """Select the copper land outline supported by the board renderer.

    ``OVAL`` means a rounded-ended elongated land. The enum is deliberately
    small so every declared shape has a known KiCad mapping.
    """

    RECTANGLE = "rectangle"
    CIRCLE = "circle"
    OVAL = "oval"
    CUSTOM = "custom"


@dataclass(frozen=True, slots=True)
class PasteOpening:
    """A rectangular hole in the stencil. ``center`` is measured from its pad's centre."""

    center: Point
    width_mm: float
    height_mm: float

    def __post_init__(self) -> None:
        if not all(
            math.isfinite(length) and length > 0
            for length in (self.width_mm, self.height_mm)
        ):
            raise ValueError("paste opening needs a positive width and height")

    @property
    def corners(self) -> tuple[Point, ...]:
        """Measured from the pad's centre as well."""
        x, y = self.width_mm / 2, self.height_mm / 2
        return tuple(
            Point(self.center.x_mm + across, self.center.y_mm + along)
            for across, along in ((-x, -y), (x, -y), (x, y), (-x, y))
        )


@dataclass(frozen=True, slots=True)
class Pad[Pin: StrEnum]:
    """Describe one solderable copper land in package-local coordinates.

    ``pin`` identifies the logical electrical contact; the shell of a USB-C
    socket is one contact with four legs and a pad for each. ``number`` is the
    KiCad pad identity used to distinguish those pieces of copper; it is not a
    silkscreen label. ``center`` is measured from the component centre, and
    width, height and drill are in millimetres. Through-hole drill size must
    leave copper around the hole. ``slot_mm`` replaces ``drill_mm`` with an
    oblong hole of that width and height. ``plated=False`` makes a bare hole for
    a peg: it has the size of its hole, no copper and therefore no net, and its
    ``pin`` only names the contact it stands beside. ``paste=False`` leaves a
    surface pad free of solder paste, for bare copper that receives no part.
    Paste covers the whole pad, unless ``paste_openings`` lists smaller rectangles
    from the maker's stencil drawing; where two of them overlap, they are one
    opening. The renderer turns these choices into KiCad pad shape, layers, size,
    drill, number and (when connected) net. Valid values do not prove they match
    the component's manufacturer drawing.
    """

    pin: Pin
    center: Point
    width_mm: float
    height_mm: float
    kind: PadKind = PadKind.SURFACE
    shape: PadShape = PadShape.RECTANGLE
    drill_mm: float = 0.0
    number: str | None = None
    # Optional rectangle-anchored polygon, in pad-local millimetres/Y-up.
    polygon: tuple[Point, ...] = ()
    solder_mask_margin_mm: float | None = None
    solid_zone_connection: bool = False
    slot_mm: tuple[float, float] | None = None
    plated: bool = True
    paste: bool = True
    paste_openings: tuple[PasteOpening, ...] = ()

    def __post_init__(self) -> None:
        """Reject values that could produce ambiguous or unmanufacturable pads.

        Typed pins and enums keep the renderer from receiving unrelated
        component data. Positive finite copper dimensions give a real land;
        finite nonnegative drills support SMD's zero drill and PTH's positive
        drill. A through-hole drill must be smaller than both copper spans so
        an annulus remains. Circle pads need equal spans, and safe physical
        numbers keep generated KiCad identifiers predictable.
        """
        if not isinstance(cast(object, self.pin), StrEnum):
            raise ValueError("pad pin must be a typed pin enum")
        if not isinstance(cast(object, self.center), Point):
            raise ValueError("pad center must be a Point")
        if any(
            not isinstance(value, Real)
            or isinstance(cast(object, value), bool)
            or not math.isfinite(value)
            or value <= 0
            for value in (self.width_mm, self.height_mm)
        ):
            raise ValueError("pad copper dimensions must be finite and positive")
        if (
            not isinstance(self.drill_mm, Real)
            or isinstance(cast(object, self.drill_mm), bool)
            or not math.isfinite(self.drill_mm)
            or self.drill_mm < 0
        ):
            raise ValueError("pad drill must be finite and nonnegative")
        self._validate_geometry()
        self._validate_polygon()
        self._validate_paste_openings()
        margin = self.solder_mask_margin_mm
        if margin is not None and (not math.isfinite(margin) or margin < 0):
            raise ValueError("pad mask margin must be finite and nonnegative")
        if not isinstance(cast(object, self.physical_number), str) or not re.fullmatch(
            r"[A-Za-z0-9_]+", self.physical_number
        ):
            raise ValueError("pad needs a safe physical number")

    def _validate_geometry(self) -> None:
        if not isinstance(cast(object, self.kind), PadKind) or not isinstance(
            cast(object, self.shape), PadShape
        ):
            raise ValueError("pad kind and shape must use their enums")
        if self.shape is PadShape.CIRCLE and self.width_mm != self.height_mm:
            raise ValueError("circle pad needs equal width and height")
        if self.kind is PadKind.SURFACE:
            if self.hole_mm != (0, 0):
                raise ValueError("surface pad cannot have a drill")
            if not self.plated:
                raise ValueError("only a hole can be unplated")
            return
        if self.slot_mm is not None and self.drill_mm != 0:
            raise ValueError("a hole has either a drill or a slot size")
        copper, hole = (self.width_mm, self.height_mm), self.hole_mm
        if not self.plated:
            if copper != hole or self.shape not in (PadShape.CIRCLE, PadShape.OVAL):
                raise ValueError(
                    "unplated pad must be round or oval, sized as its hole"
                )
        elif not all(
            0 < inner < outer for inner, outer in zip(hole, copper, strict=True)
        ):
            raise ValueError("through-hole pad drill must fit inside copper")

    def _validate_polygon(self) -> None:
        if self.shape is PadShape.CUSTOM:
            if self.kind is not PadKind.SURFACE or len(self.polygon) < 3:
                raise ValueError("custom surface pad needs a polygon")
            if any(
                not isinstance(cast(object, point), Point) for point in self.polygon
            ):
                raise ValueError("custom pad vertices must be Points")
            if len(set(self.polygon)) != len(self.polygon):
                raise ValueError("custom pad polygon needs distinct vertices")
            if enclosed_area(self.polygon) < 1e-12:
                raise ValueError("custom pad polygon needs nonzero area")
        elif self.polygon:
            raise ValueError("polygon requires a custom pad")

    def _validate_paste_openings(self) -> None:
        """Paste beside the copper would run to the next contact."""
        if not self.paste_openings:
            return
        if self.kind is not PadKind.SURFACE or not self.paste:
            raise ValueError("only a surface pad with solder paste has paste openings")
        copper = (
            Point(-self.width_mm / 2, -self.height_mm / 2),
            Point(self.width_mm / 2, self.height_mm / 2),
            *self.polygon,
        )
        across = [point.x_mm for point in copper]
        along = [point.y_mm for point in copper]
        # The rounding of a sum such as 0.075 + 0.65 / 2 is not a mistake.
        rounding = 1e-9
        if not all(
            min(across) - rounding <= corner.x_mm <= max(across) + rounding
            and min(along) - rounding <= corner.y_mm <= max(along) + rounding
            for opening in self.paste_openings
            for corner in opening.corners
        ):
            raise ValueError("paste opening must lie on its pad")

    @property
    def hole_mm(self) -> tuple[float, float]:
        """Width and height of the hole, both zero on a surface pad."""
        return self.slot_mm or (self.drill_mm, self.drill_mm)

    @property
    def physical_number(self) -> str:
        """Return the KiCad pad number, defaulting to the logical pin label."""
        return self.number if self.number is not None else str(self.pin)
