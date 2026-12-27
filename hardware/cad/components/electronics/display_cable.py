"""The flat cable of the screen, hanging in the space reserved for its slack."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.components.display_cable import DISPLAY_CABLE_WIDTH_MM
from shared.electronics.base import ComponentReference

from . import references
from .appearance import WHITE_PLASTIC, dress
from .cable_path import screen_cable_path, strip_outline

if TYPE_CHECKING:
    import bpy

# Not in the contract; typical of a 0.5 mm flat cable with its stiffeners.
_THICKNESS_MM = 0.3


class DisplayCable(Component):
    fit_check = True

    def __init__(self) -> None:
        super().__init__(references.DISPLAY_CABLE)

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
        palette: dict[str, bpy.types.Material],
    ) -> tuple[bpy.types.Object, ...]:
        middle, half = d.SCREEN_CENTER_MM[1], DISPLAY_CABLE_WIDTH_MM / 2.0
        cable = solids.prism(
            self.reference,
            strip_outline(screen_cable_path(), _THICKNESS_MM),
            (middle - half, middle + half),
            collection,
            axis="y",
        )
        cable["purpose"] = "Flat cable between the screen and the circuit board"
        # Both ends sit inside a connector.
        mates = (references.DISPLAY_MODULE, ComponentReference.DISPLAY_CONNECTOR.value)
        return (dress(cable, self.reference, WHITE_PLASTIC, mates=mates),)
