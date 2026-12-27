"""Whatever passes through the walls and the floor of the case.

Role: rocker, USB-C plug and warm air in the front wall, the way out for the microSD card,
the air inlets under the Pi, the notches that lift the plate and the marks for the feet.
"""

from dataclasses import replace

import bpy

from cad.components.printable.board_case import (
    FOOT_MARK_DEPTH_MM,
    FOOT_MARK_DIAMETER_MM,
)
from cad.harness.base.blender import modeling
from cad.harness.base.blender.modeling import Prism
from shared import dimensions as shared
from shared.dimensions import Circle, Rect
from shared.dimensions.shapes import Span

# Cutters go this far past a surface that they open.
_OVERLAP_MM = shared.BOOLEAN_THROUGH_OVERLAP_MM
_OUTSIDE_MM = shared.CASE_OUTLINE_MM
_FRONT_MM = _OUTSIDE_MM.y0
_CAVITY_MM = shared.CASE_CAVITY_OUTLINE_MM


def cut_openings(case: bpy.types.Object, construction: bpy.types.Collection) -> None:
    """Cut every opening; features that meet each other go in different batches."""
    for name, prisms in (
        ("Front_Wall", (_rocker_pocket(), *_front_openings())),
        ("Rocker_Aperture", (_rocker_aperture(),)),
        ("Floor", (_card_way(), *_vents(), *_foot_marks())),
        ("Ledge_And_Rim", (_card_ledge_cut(), *_finger_notches())),
    ):
        modeling.cut_prisms(case, prisms, f"Cutter_{name}", construction)


def _through_front_wall(x_mm: Span, z_mm: Span) -> Prism:
    """A straight way from the outside into the cavity."""
    y_mm = (_FRONT_MM - _OVERLAP_MM, _CAVITY_MM.y0 + _OVERLAP_MM)
    return Prism(Rect(*x_mm, *y_mm), z_mm)


def _front_openings() -> list[Prism]:
    """The USB-C plug reaches the board; warm air leaves beside the Pi."""
    return [
        _through_front_wall(shared.CASE_USB_OPENING_X_MM, shared.CASE_USB_OPENING_Z_MM),
        *(
            _through_front_wall(slot, shared.CASE_OUTLET_SLOT_Z_MM)
            for slot in shared.CASE_OUTLET_SLOTS_X_MM
        ),
    ]


def _rocker_pocket() -> Prism:
    """Thins the wall from inside to the panel that the rocker snaps into."""
    x = shared.CASE_ROCKER_APERTURE_CENTER_X_MM
    half_width = shared.CASE_ROCKER_POCKET_WIDTH_MM / 2.0
    panel_back = _FRONT_MM + shared.CASE_ROCKER_PANEL_THICKNESS_MM
    return Prism(
        Rect(x - half_width, x + half_width, panel_back, _CAVITY_MM.y0 + _OVERLAP_MM),
        shared.CASE_ROCKER_POCKET_Z_MM,
    )


def _rocker_aperture() -> Prism:
    """The rocker's own cutout, through the thin panel only."""
    x, z = (
        shared.CASE_ROCKER_APERTURE_CENTER_X_MM,
        shared.CASE_ROCKER_APERTURE_CENTER_Z_MM,
    )
    half_width, half_height = (side / 2.0 for side in shared.CASE_ROCKER_APERTURE_MM)
    panel_back = _FRONT_MM + shared.CASE_ROCKER_PANEL_THICKNESS_MM
    return Prism(
        Rect(
            x - half_width,
            x + half_width,
            _FRONT_MM - _OVERLAP_MM,
            panel_back + _OVERLAP_MM,
        ),
        (z - half_height, z + half_height),
    )


def _card_way() -> Prism:
    """The hatch, and above it the pocket in the side wall where the card slides out."""
    return Prism(
        shared.CASE_HATCH_OPENING_MM, (-_OVERLAP_MM, shared.CASE_CARD_POCKET_Z_MM[1])
    )


def _card_ledge_cut() -> Prism:
    """Takes the board ledge away above the card, so its tip cannot catch."""
    cut, (bottom, top) = shared.CASE_CARD_LEDGE_CUT_MM, shared.CASE_CARD_LEDGE_CUT_Z_MM
    return Prism(replace(cut, x0=cut.x0 - _OVERLAP_MM), (bottom, top + _OVERLAP_MM))


def _vents() -> list[Prism]:
    """Air inlets in the floor under the Pi."""
    return [
        Prism(vent, (-_OVERLAP_MM, shared.CASE_FLOOR_MM + _OVERLAP_MM))
        for vent in shared.CASE_VENTS_MM
    ]


def _foot_marks() -> list[Prism]:
    """Shallow recesses that show where the rubber feet go."""
    return [
        Prism(
            Circle(x, y, FOOT_MARK_DIAMETER_MM / 2.0),
            (-_OVERLAP_MM, FOOT_MARK_DEPTH_MM),
        )
        for x, y in shared.CASE_FOOT_POSITIONS_MM
    ]


def _finger_notches() -> list[Prism]:
    """Cuts in the front rim, deep enough to reach under the plate and lift it."""
    return [
        Prism(
            replace(notch, y0=notch.y0 - _OVERLAP_MM),
            (
                shared.CASE_FINGER_NOTCH_BOTTOM_Z_MM,
                shared.CASE_HEIGHT_MM + _OVERLAP_MM,
            ),
        )
        for notch in shared.CASE_FINGER_NOTCHES_MM
    ]
