"""The plug of the power supply in the front wall, with the start of its cable."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.outlines import circle, rounded_rectangle
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.dimensions.layout_bodies import CONTRACT, BodyKind, fixed_bodies

from . import references
from .appearance import BLACK_PLASTIC, dress

if TYPE_CHECKING:
    import bpy

# Only pictures use these.
_EDGE_RADIUS_MM = 2.0
_CABLE_DIAMETER_MM = 3.5
_CABLE_STUB_MM = 30.0


class PowerPlug(Component):
    """Drawn in the place that the collision model keeps for the plug."""

    fit_check = True

    def __init__(self) -> None:
        super().__init__(references.POWER_PLUG)

    @property
    def object_names(self) -> tuple[str, ...]:
        return (self.reference, f"{self.reference}_Cable")

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
        palette: dict[str, bpy.types.Material],
    ) -> tuple[bpy.types.Object, ...]:
        plug = next(
            body for body in fixed_bodies(CONTRACT) if body.kind is BodyKind.PLUG
        )
        place = plug.outline
        front = d.Rect(place.x0, place.x1, *plug.z_mm)
        parts = (
            solids.prism(
                self.object_names[0],
                rounded_rectangle(front, _EDGE_RADIUS_MM),
                (place.y0, place.y1),
                collection,
                axis="y",
            ),
            solids.prism(
                self.object_names[1],
                circle(front.centre_mm, _CABLE_DIAMETER_MM),
                (place.y0 - _CABLE_STUB_MM, place.y0),
                collection,
                axis="y",
            ),
        )
        return tuple(dress(part, self.reference, BLACK_PLASTIC) for part in parts)
