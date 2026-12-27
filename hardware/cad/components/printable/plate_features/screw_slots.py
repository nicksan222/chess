"""Slots and head recesses of the plate screws.

Each pair points at the middle of the plate, so the plate can grow and shrink with
temperature without bending. Beside the playing area a recess comes so close to the line
around the squares that no printer could make the wall between them; there it opens into the
line instead.
"""

from __future__ import annotations

from math import dist, sqrt
from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.outlines import slot
from shared import dimensions as d
from shared.dimensions import Circle, Rect
from shared.dimensions.shapes import Point, gap

from .heights import THROUGH_MM, TOP_Z_MM, from_above
from .playing_area import GROOVE_FLOOR_Z_MM, GROOVES_OUTLINE_MM

if TYPE_CHECKING:
    import bpy

_RECESS_WIDTH_MM, _RECESS_LENGTH_MM, _RECESS_DEPTH_MM = d.TILE_PLATE_SCREW_RECESS_MM
_MIDDLE_MM: Point = (0.0, d.TILE_PLATE_CENTER_Y_MM)


def screw_slots(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """Slots for the screws themselves, right through the plate."""
    return [
        solids.prism(
            f"Cutter_Screw_Slot_{index}",
            slot(place, d.TILE_PLATE_SCREW_SLOT_MM, _inwards(place)),
            THROUGH_MM,
            construction,
        )
        for index, place in enumerate(d.TILE_PLATE_SCREW_POSITIONS_MM)
    ]


def screw_recesses(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """Recesses that take the screw heads below the surface."""
    return [
        solids.prism(
            f"Cutter_Screw_Recess_{index}",
            slot(place, (_RECESS_WIDTH_MM, _RECESS_LENGTH_MM), _inwards(place)),
            from_above(TOP_Z_MM - _RECESS_DEPTH_MM),
            construction,
        )
        for index, place in enumerate(d.TILE_PLATE_SCREW_POSITIONS_MM)
    ]


def recess_mouths(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """Openings into the line around the squares, where the wall would be too thin."""
    radius = _RECESS_WIDTH_MM / 2.0
    # Chord of the recess's round end where the wall beside it reaches printable width.
    width = 2.0 * sqrt(radius**2 - (radius - d.FDM_MIN_FEATURE_MM) ** 2)
    ends = [_inner_end(place) for place in d.TILE_PLATE_SCREW_POSITIONS_MM]
    return [
        solids.box(
            f"Cutter_Recess_Mouth_{index}",
            _strip((end.x, end.y), _nearest_on_line((end.x, end.y)), width),
            from_above(GROOVE_FLOOR_Z_MM),
            construction,
        )
        for index, end in enumerate(ends)
        if gap(end, GROOVES_OUTLINE_MM) < d.FDM_MIN_FEATURE_MM
    ]


def _inwards(place: Point) -> Point:
    return (_MIDDLE_MM[0] - place[0], _MIDDLE_MM[1] - place[1])


def _inner_end(place: Point) -> Circle:
    """The round end of a recess that lies nearer to the middle of the plate."""
    x, y = _inwards(place)
    step = (_RECESS_LENGTH_MM - _RECESS_WIDTH_MM) / 2.0 / dist(place, _MIDDLE_MM)
    return Circle(place[0] + step * x, place[1] + step * y, _RECESS_WIDTH_MM / 2.0)


def _nearest_on_line(place: Point) -> Point:
    """The nearest point in the middle of the line around the squares."""
    line = GROOVES_OUTLINE_MM.grown(-d.TILE_PLATE_GROOVE_WIDTH_MM / 2.0)
    return (
        min(max(place[0], line.x0), line.x1),
        min(max(place[1], line.y0), line.y1),
    )


def _strip(a: Point, b: Point, width: float) -> Rect:
    """A strip between two points that lie beside or above each other."""
    half = width / 2.0
    if a[1] == b[1]:
        return Rect(min(a[0], b[0]), max(a[0], b[0]), a[1] - half, a[1] + half)
    return Rect(a[0] - half, a[0] + half, min(a[1], b[1]), max(a[1], b[1]))
