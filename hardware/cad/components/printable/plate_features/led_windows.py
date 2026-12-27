"""One window per square over its LED, with a pocket below for the package and its film."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from shared import dimensions as d
from shared.dimensions import Rect

from .heights import THROUGH_MM, from_below

if TYPE_CHECKING:
    import bpy


def led_pockets(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """Pockets in the underside; the diffuser film sticks to the roof of each."""
    *size, depth = d.TILE_PLATE_LED_POCKET_MM
    return [
        solids.box(
            f"Cutter_LED_Pocket_{square.name}",
            Rect.centred(square.led_position_mm, (size[0], size[1])),
            from_below(depth),
            construction,
        )
        for square in d.BOARD_SQUARES
    ]


def led_windows(construction: bpy.types.Collection) -> list[bpy.types.Object]:
    """Openings through the roof of the pockets, as wide as the light of the LED."""
    return [
        solids.box(
            f"Cutter_LED_Window_{square.name}",
            Rect.centred(square.led_position_mm, d.TILE_PLATE_LED_WINDOW_MM),
            THROUGH_MM,
            construction,
        )
        for square in d.BOARD_SQUARES
    ]
