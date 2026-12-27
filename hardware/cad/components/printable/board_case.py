"""The printable case: an open tub that carries the board, the screen and the plate.

Role: the case as one component, with its inspection view. Every size and place comes from
`shared.dimensions`. The geometry is split by feature: `case_shell.py` makes the tub,
`case_supports.py` what stands in it and holds screws, `case_openings.py` whatever passes
through its walls and floor.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.harness.base.component import PrintableComponent
from shared import dimensions as shared
from shared.components.rubber_foot import RUBBER_FOOT_DIAMETER_MM

if TYPE_CHECKING:
    import bpy

# A shallow recess shows where each rubber foot goes. Two printed layers are enough to
# feel its edge, and the foot still stands far below the hatch cover and its screws.
FOOT_MARK_DEPTH_MM = 0.4
FOOT_MARK_DIAMETER_MM = RUBBER_FOOT_DIAMETER_MM + 2.0 * shared.FDM_MIN_FIT_CLEARANCE_MM

# Dark in the renders, like the ASA it is ordered in.
CASE_COLOR = (0.035, 0.045, 0.05, 1.0)
CASE_ROUGHNESS = 0.32


class BoardCase(PrintableComponent):
    output_name = "board-case"
    scene_name = "Printable Board Case"
    camera_location = (330.0, -560.0, 420.0)
    camera_target = (0.0, shared.CASE_CENTER_OFFSET_Y_MM - 20.0, 0.0)
    volume_property = "case_volume_mm3"

    def __init__(self) -> None:
        super().__init__("Printable_Board_Case")

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
        palette: dict[str, bpy.types.Material],
    ) -> tuple[bpy.types.Object, ...]:
        from cad.components.printable import case_openings, case_shell, case_supports
        from cad.harness.base.blender import materials

        case = case_shell.make_tub(self.reference, collection, construction)
        # Supports first: an opening may pass through a support, never the other way.
        case_supports.add_supports(case, construction)
        case_openings.cut_openings(case, construction)
        case.data.materials.append(
            materials.solid("Graphite printable case", CASE_COLOR, CASE_ROUGHNESS)
        )
        case["purpose"] = "Open tub for one PCB, the screen posts and the plate"
        return (case,)
