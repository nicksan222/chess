"""The printable hatch cover: a flat plate under the floor that closes the card hatch.

Role: a separate part, so the microSD card can be changed without opening the case. Two
screws hold it in the case's own inserts. It lies on the outside of the floor, between
the feet, in assembly coordinates: its top is the underside of the case.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components.printable.board_case import CASE_COLOR, CASE_ROUGHNESS
from cad.harness.base.component import PrintableComponent
from shared import dimensions as shared
from shared.dimensions import Circle

if TYPE_CHECKING:
    import bpy


class HatchCover(PrintableComponent):
    output_name = "hatch-cover"
    size_mm = (
        *shared.CASE_HATCH_COVER_MM.size_mm,
        shared.CASE_HATCH_COVER_THICKNESS_MM,
    )

    def __init__(self) -> None:
        super().__init__("Printable_Hatch_Cover")

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
    ) -> tuple[bpy.types.Object, ...]:
        from cad.harness.base.blender import materials, modeling
        from cad.harness.base.blender.modeling import Prism

        thickness = shared.CASE_HATCH_COVER_THICKNESS_MM
        overlap = shared.BOOLEAN_THROUGH_OVERLAP_MM
        cover = modeling.upright_solid(
            self.reference,
            # Rounded like the case, whose corner it lies beside.
            Prism(
                shared.CASE_HATCH_COVER_MM,
                (-thickness, 0.0),
                shared.CASE_OUTER_RADIUS_MM,
            ),
            collection,
        )
        modeling.cut_prisms(
            cover,
            [
                Prism(
                    Circle(x, y, shared.CASE_HATCH_SCREW_HOLE_DIAMETER_MM / 2.0),
                    (-thickness - overlap, overlap),
                )
                for x, y in shared.CASE_HATCH_SCREW_POSITIONS_MM
            ],
            "Cutter_Hatch_Screw_Holes",
            construction,
        )
        cover.data.materials.append(
            materials.solid("Graphite hatch cover", CASE_COLOR, CASE_ROUGHNESS)
        )
        cover["purpose"] = "Closes the card hatch from below"
        return (cover,)
