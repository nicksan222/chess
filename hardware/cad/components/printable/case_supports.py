"""What stands in the case and holds screws: board bosses, screen posts, insert holes.

Role: twenty bosses stop the board from bending and carry the middle of the plate. Four
posts carry the screen, so a finger never presses on the board. Every support starts
inside the floor, so it grows out of it as one solid.
"""

import bpy

from cad.harness.base.blender import modeling
from cad.harness.base.blender.modeling import Prism
from shared import dimensions as shared
from shared.dimensions import Circle

_OVERLAP_MM = shared.BOOLEAN_THROUGH_OVERLAP_MM
_FOOT_Z_MM = shared.CASE_FLOOR_MM - _OVERLAP_MM


def add_supports(case: bpy.types.Object, construction: bpy.types.Collection) -> None:
    """Stand the bosses and posts on the floor, then cut every hole for a screw."""
    modeling.add_prisms(
        case, (*_board_bosses(), *_post_bases()), "Supports", construction
    )
    # A post stands on its own wider base, so the two cannot share a batch.
    modeling.add_prisms(case, _posts(), "Screen_Posts", construction)
    modeling.cut_prisms(case, _insert_holes(), "Cutter_Insert_Holes", construction)
    modeling.cut_prisms(case, _post_holes(), "Cutter_Post_Holes", construction)
    modeling.cut_prisms(
        case, _post_counterbores(), "Cutter_Post_Counterbores", construction
    )


def _board_bosses() -> list[Prism]:
    radius = shared.PCB_SUPPORT_BOSS_DIAMETER_MM / 2.0
    return [
        Prism(Circle(x, y, radius), (_FOOT_Z_MM, shared.PCB_UNDERSIDE_Z_MM))
        for x, y in shared.PCB_SUPPORT_POSITIONS_MM
    ]


def _on_every_post(diameter: float, bottom: float, top: float) -> list[Prism]:
    return [
        Prism(Circle(x, y, diameter / 2.0), (bottom, top))
        for x, y in shared.SCREEN_POST_POSITIONS_MM
    ]


def _post_bases() -> list[Prism]:
    return _on_every_post(
        shared.SCREEN_POST_BASE_DIAMETER_MM,
        _FOOT_Z_MM,
        shared.SCREEN_POST_BASE_TOP_Z_MM,
    )


def _posts() -> list[Prism]:
    return _on_every_post(
        shared.SCREEN_POST_DIAMETER_MM, _FOOT_Z_MM, shared.SCREEN_POST_TOP_Z_MM
    )


def _post_holes() -> list[Prism]:
    """The screen screws come from below; their holes leave room to centre the glass."""
    return _on_every_post(
        shared.SCREEN_POST_HOLE_DIAMETER_MM,
        -_OVERLAP_MM,
        shared.SCREEN_POST_TOP_Z_MM + _OVERLAP_MM,
    )


def _post_counterbores() -> list[Prism]:
    """Heads and washers sink into the floor, clear of the table."""
    return _on_every_post(
        shared.SCREEN_POST_COUNTERBORE_DIAMETER_MM,
        -_OVERLAP_MM,
        shared.SCREEN_POST_COUNTERBORE_DEPTH_MM,
    )


def _insert_holes() -> list[Prism]:
    """Blind holes for brass inserts: from above in bosses and shelf, below at the hatch."""
    radius = shared.CASE_INSERT_HOLE_DIAMETER_MM / 2.0
    depth = shared.CASE_INSERT_HOLE_DEPTH_MM
    from_above = [
        Prism(Circle(x, y, radius), (surface - depth, surface + _OVERLAP_MM))
        for surface, points in (
            (shared.PCB_UNDERSIDE_Z_MM, shared.PCB_SUPPORT_POSITIONS_MM),
            (shared.TILE_PLATE_UNDERSIDE_Z_MM, shared.TILE_PLATE_SCREW_POSITIONS_MM),
        )
        for x, y in points
    ]
    from_below = [
        Prism(Circle(x, y, radius), (-_OVERLAP_MM, depth))
        for x, y in shared.CASE_HATCH_SCREW_POSITIONS_MM
    ]
    return from_above + from_below
