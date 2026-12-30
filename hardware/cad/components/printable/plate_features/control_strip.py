"""The control strip: a frame around the screen, and room for the sockets of the Pi."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.outlines import circle, rounded_rectangle
from shared import dimensions as d
from shared.dimensions import Circle, Shape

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


def screen_pockets(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """Hollows over what stands up at both ends of the screen, in the order of the contract.

    Four over the screw heads, one over the end with the pins, one over the touch cable.
    """
    return [
        _pocket(f"Cutter_Screen_Pocket_{index}", shape, depth, construction)
        for index, (shape, depth) in enumerate(d.TILE_PLATE_SCREEN_POCKETS_MM)
    ]


def _pocket(
    name: str, shape: Shape, depth: float, construction: bpy.types.Collection
) -> bpy.types.Object:
    heights = from_below(depth)
    if isinstance(shape, Circle):
        outline = circle((shape.x, shape.y), 2.0 * shape.radius)
        return solids.prism(name, outline, heights, construction)
    return solids.box(name, shape, heights, construction)


def pi_socket_relief(construction: bpy.types.Collection) -> bpy.types.Object:
    """Thins the plate from below over the tall USB and Ethernet sockets."""
    return solids.box(
        "Cutter_Pi_Socket_Relief",
        d.TILE_PLATE_PI_RELIEF_MM,
        from_below(d.TILE_PLATE_PI_RELIEF_DEPTH_MM),
        construction,
    )
