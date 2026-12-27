"""The tub of the case: a block hollowed in three steps, from the rim down to the floor.

Role: the walls, the shelf for the plate, the pocket and ledge for the circuit board and
the floor. Each step is cut a little into the space already open above it, so no two
cutter faces lie in one plane.
"""

import bpy

from cad.harness.base.blender import modeling
from cad.harness.base.blender.modeling import Prism
from shared import dimensions as shared


def make_tub(
    name: str, collection: bpy.types.Collection, construction: bpy.types.Collection
) -> bpy.types.Object:
    """The empty case.

    Only its upright corners are round. A radius along the level edges would leave the rim
    and the wall beside the card pocket almost no thickness at their ends.
    """
    tub = modeling.upright_solid(
        name,
        Prism(
            shared.CASE_OUTLINE_MM,
            (0.0, shared.CASE_HEIGHT_MM),
            shared.CASE_OUTER_RADIUS_MM,
        ),
        collection,
    )
    overlap = shared.BOOLEAN_THROUGH_OVERLAP_MM
    steps = {
        # A corner radius of one gap still leaves a square plate its full gap.
        "Plate_Rebate": Prism(
            shared.CASE_PLATE_REBATE_OUTLINE_MM,
            (shared.TILE_PLATE_UNDERSIDE_Z_MM, shared.CASE_HEIGHT_MM + overlap),
            shared.TILE_PLATE_GAP_PER_SIDE_MM,
        ),
        "Board_Pocket": Prism(
            shared.PCB_POCKET_OUTLINE_MM,
            (shared.PCB_UNDERSIDE_Z_MM, shared.TILE_PLATE_UNDERSIDE_Z_MM + overlap),
            shared.PCB_POCKET_RADIUS_MM,
        ),
        "Cavity": Prism(
            shared.CASE_CAVITY_OUTLINE_MM,
            (shared.CASE_FLOOR_MM, shared.PCB_UNDERSIDE_Z_MM + overlap),
        ),
    }
    for step, space in steps.items():
        modeling.cut_prisms(tub, (space,), f"Cutter_{step}", construction)
    return tub
