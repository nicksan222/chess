"""The checkerboard and the seats of the pieces, cut into the top face."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from shared import dimensions as d
from shared.dimensions import Rect

from .heights import COLOUR_CHANGE_Z_MM, TOP_Z_MM, from_above

if TYPE_CHECKING:
    import bpy

GROOVE_FLOOR_Z_MM = TOP_Z_MM - d.TILE_PLATE_GROOVE_DEPTH_MM
# Outer edge of the line around the playing area.
GROOVES_OUTLINE_MM = Rect.centred(
    (0.0, 0.0), (d.PLAYING_SPAN_MM, d.PLAYING_SPAN_MM)
).grown(d.TILE_PLATE_GROOVE_WIDTH_MM / 2.0)

# Nine lines bound eight squares, so the playing area is outlined too.
_GRID_LINES_MM = tuple(
    -d.PLAYING_SPAN_MM / 2.0 + index * d.SQUARE_SIZE_MM
    for index in range(d.GRID_COUNT + 1)
)


def grooves_along_y(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """The nine lines between the columns."""
    half = d.TILE_PLATE_GROOVE_WIDTH_MM / 2.0
    y0, y1 = GROOVES_OUTLINE_MM.y0, GROOVES_OUTLINE_MM.y1
    return [
        solids.box(
            f"Cutter_Groove_Y_{index}",
            Rect(x - half, x + half, y0, y1),
            from_above(GROOVE_FLOOR_Z_MM),
            construction,
        )
        for index, x in enumerate(_GRID_LINES_MM)
    ]


def grooves_along_x(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """The nine lines between the rows. They cross the others, so they are cut apart."""
    half = d.TILE_PLATE_GROOVE_WIDTH_MM / 2.0
    x0, x1 = GROOVES_OUTLINE_MM.x0, GROOVES_OUTLINE_MM.x1
    return [
        solids.box(
            f"Cutter_Groove_X_{index}",
            Rect(x0, x1, y - half, y + half),
            from_above(GROOVE_FLOOR_Z_MM),
            construction,
        )
        for index, y in enumerate(_GRID_LINES_MM)
    ]


def dark_squares(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """Half the squares, cut through the light skin so the dark body shows."""
    # Ends inside the groove, where nothing is left to cut: no face lies on another.
    side = d.SQUARE_SIZE_MM - d.TILE_PLATE_GROOVE_WIDTH_MM / 2.0
    return [
        solids.box(
            f"Cutter_Dark_Square_{square.name}",
            Rect.centred(square.centre_mm, (side, side)),
            from_above(COLOUR_CHANGE_Z_MM),
            construction,
        )
        for square in d.BOARD_SQUARES.dark_squares
    ]


def piece_seats(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """A square ring channel in every square, for the ring foot of a piece."""
    seats: list[bpy.types.Object] = []
    for shade, surface_z in (("Dark", COLOUR_CHANGE_Z_MM), ("Light", TOP_Z_MM)):
        ring = _seat_ring(
            shade, surface_z - d.TILE_PLATE_PIECE_SEAT_DEPTH_MM, construction
        )
        places = [
            (f"Cutter_Piece_Seat_{square.name}", (*square.centre_mm, 0.0))
            for square in d.BOARD_SQUARES
            if square.is_dark == (shade == "Dark")
        ]
        seats += solids.copies(ring, places, construction)
    return seats


def _seat_ring(
    shade: str, floor_z: float, construction: bpy.types.Collection
) -> bpy.types.Object:
    """One channel around the origin; the island in its middle stays standing."""
    from cad.harness.base.blender import modeling

    low, high = from_above(floor_z)
    outer, inner = (
        Rect.centred((0.0, 0.0), (side, side))
        for side in (
            d.TILE_PLATE_PIECE_SEAT_SIDE_MM,
            d.TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM,
        )
    )
    ring = solids.box(f"Cutter_Seat_Ring_{shade}", outer, (low, high), construction)
    past = d.BOOLEAN_RECESS_OVERLAP_MM
    island = solids.box(
        f"Seat_Island_{shade}", inner, (low - past, high + past), construction
    )
    modeling.cut_batch(ring, [island], f"Kept_Seat_Island_{shade}")
    return ring
