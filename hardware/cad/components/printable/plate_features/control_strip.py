"""The control strip: a frame around the screen, and room for the sockets of the Pi."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.outlines import rounded_rectangle
from shared import dimensions as d

from .heights import THROUGH_MM, from_below

if TYPE_CHECKING:
    import bpy


def screen_opening(construction: bpy.types.Collection) -> bpy.types.Object:
    """The opening that the glass lies in."""
    return solids.prism(
        "Cutter_Screen_Opening",
        rounded_rectangle(
            d.TILE_PLATE_SCREEN_OPENING_MM, d.TILE_PLATE_SCREEN_OPENING_RADIUS_MM
        ),
        THROUGH_MM,
        construction,
    )


def pi_socket_relief(construction: bpy.types.Collection) -> bpy.types.Object:
    """Thins the plate from below over the tall USB and Ethernet sockets."""
    return solids.box(
        "Cutter_Pi_Socket_Relief",
        d.TILE_PLATE_PI_RELIEF_MM,
        from_below(d.TILE_PLATE_PI_RELIEF_DEPTH_MM),
        construction,
    )
