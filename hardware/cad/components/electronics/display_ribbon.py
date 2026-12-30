"""The ribbon between the screen and the circuit board: two plugs and the folded wires."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.components.display_ribbon import DISPLAY_RIBBON_WIRE_DIAMETER_MM
from shared.components.touchscreen import (
    TOUCHSCREEN_PIN_COUNT,
    TOUCHSCREEN_PIN_PITCH_MM,
)
from shared.dimensions.layout_bodies import CONTRACT, ribbon_plugs
from shared.electronics.references import ComponentReference

from . import references
from .appearance import BLACK_PLASTIC, WHITE_PLASTIC, dress
from .ribbon_path import screen_ribbon_path, strip_outline

if TYPE_CHECKING:
    import bpy

# Fourteen wires side by side, as wide as their row of pins and one wire.
_WIDTH_MM = (
    TOUCHSCREEN_PIN_COUNT - 1
) * TOUCHSCREEN_PIN_PITCH_MM + DISPLAY_RIBBON_WIRE_DIAMETER_MM


class DisplayRibbon(Component):
    def __init__(self) -> None:
        super().__init__(references.DISPLAY_RIBBON)

    @property
    def object_names(self) -> tuple[str, ...]:
        return (
            self.reference,
            references.RIBBON_PLUG_AT_SCREEN,
            references.RIBBON_PLUG_AT_BOARD,
        )

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
    ) -> tuple[bpy.types.Object, ...]:
        middle, half = d.SCREEN_CENTER_MM[1], _WIDTH_MM / 2.0
        at_screen, at_board = ribbon_plugs(CONTRACT)
        wires = solids.prism(
            self.reference,
            strip_outline(screen_ribbon_path(), DISPLAY_RIBBON_WIRE_DIAMETER_MM),
            (middle - half, middle + half),
            collection,
            axis="y",
        )
        wires["purpose"] = "Ribbon with 14 wires between the screen and the board"
        # The pins of the module name the ribbon themselves; the exported ones cannot.
        plugs = (
            (references.RIBBON_PLUG_AT_SCREEN, at_screen, ()),
            (
                references.RIBBON_PLUG_AT_BOARD,
                at_board,
                (ComponentReference.DISPLAY_CONNECTOR.value,),
            ),
        )
        return (
            dress(wires, self.reference, WHITE_PLASTIC),
            *(
                dress(
                    solids.box(name, body.outline, body.z_mm, collection),
                    self.reference,
                    BLACK_PLASTIC,
                    mates=mates,
                )
                for name, body, mates in plugs
            ),
        )
