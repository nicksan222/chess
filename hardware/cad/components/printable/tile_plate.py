"""The plate that closes the case; it carries the squares and frames the screen.

One closed body in assembly coordinates. It is printed lying on its flat underside, dark at
first and light from `COLOUR_CHANGE_Z_MM` up: one filament change draws the checkerboard,
because the dark squares are cut down to that height. `plate_features/` holds the cuts, one
subject per module; every size comes from `shared.dimensions`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.outlines import rounded_rectangle
from cad.components.printable.plate_features import (
    colour_change,
    control_strip,
    led_windows,
    playing_area,
    screw_slots,
)
from cad.components.printable.plate_features.heights import (
    COLOUR_CHANGE_ABOVE_BED_MM,
    TOP_Z_MM,
    UNDERSIDE_Z_MM,
)
from cad.harness.base.component import ColourChange, PrintableComponent, Skin
from shared import dimensions as d

if TYPE_CHECKING:
    import bpy

# Upright corners only: the underside lies flat on the print bed, the top in the rim.
_CORNER_RADIUS_MM = 0.8


class TilePlate(PrintableComponent):
    output_name = "tile-plate"
    size_mm = d.TILE_PLATE_SIZE_MM
    colour_change = ColourChange(
        COLOUR_CHANGE_ABOVE_BED_MM, below="dark", above="light"
    )
    # Outside the squares it is thinner on purpose under screw heads and over the screen.
    skin = Skin(
        d.Rect.centred((0.0, 0.0), (d.PLAYING_SPAN_MM, d.PLAYING_SPAN_MM)),
        d.TILE_PLATE_THINNEST_SKIN_MM,
    )

    def __init__(self) -> None:
        super().__init__("Printable_Tile_Plate")

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
    ) -> tuple[bpy.types.Object, ...]:
        plate = solids.prism(
            self.reference,
            rounded_rectangle(d.TILE_PLATE_OUTLINE_MM, _CORNER_RADIUS_MM),
            (UNDERSIDE_Z_MM, TOP_Z_MM),
            collection,
        )
        _cut_features(plate, construction)
        colour_change.colour_by_height(plate)
        plate["purpose"] = "Cover with all 64 squares and the frame of the screen"
        plate["colour_change_above_bed_mm"] = COLOUR_CHANGE_ABOVE_BED_MM
        return (plate,)


def _cut_features(plate: bpy.types.Object, construction: bpy.types.Collection) -> None:
    """Subtract every feature; the cutters of one step never touch each other."""
    from cad.harness.base.blender import modeling

    c = construction
    *screw_head_pockets, pin_end_pocket, touch_cable_pocket = (
        control_strip.screen_pockets(c)
    )
    steps = {
        "Underside": [
            *led_windows.led_pockets(c),
            control_strip.pi_socket_relief(c),
            *screw_head_pockets,
        ],
        # Each of these two reaches into the hollow before it.
        "Pins of the screen": [pin_end_pocket],
        "Touch cable": [touch_cable_pocket],
        "Openings": [
            *led_windows.led_windows(c),
            *screw_slots.screw_slots(c),
            control_strip.screen_opening(c),
        ],
        "Grooves along Y": playing_area.grooves_along_y(c),
        "Grooves along X": playing_area.grooves_along_x(c),
        "Dark squares": playing_area.dark_squares(c),
        "Piece seats": playing_area.piece_seats(c),
        "Screw recesses": screw_slots.screw_recesses(c),
        "Recess mouths": screw_slots.recess_mouths(c),
    }
    for name, cutters in steps.items():
        modeling.cut_batch(plate, cutters, name, solver="MANIFOLD")
