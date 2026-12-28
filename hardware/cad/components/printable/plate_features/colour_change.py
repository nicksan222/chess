"""Two colours from one filament change: everything above one height is light."""

from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING, cast

from .heights import COLOUR_CHANGE_Z_MM

if TYPE_CHECKING:
    import bpy

BODY_MATERIAL = "Plate body, dark"
SKIN_MATERIAL = "Plate skin, light"
_MATERIALS = (
    (BODY_MATERIAL, (0.035, 0.04, 0.045, 1.0), 0.5),
    (SKIN_MATERIAL, (0.76, 0.7, 0.57, 1.0), 0.45),
)
# Far below anything a printer resolves, far above the rounding of the mesh coordinates.
_WELD_MM = 0.001


def colour_by_height(plate: bpy.types.Object) -> None:
    """Split the faces where the filament changes and give each side its material.

    The split adds edges and no gap: the plate stays one closed body for the print
    service, and one that prints in a single colour can have the light faces painted.
    """
    import bmesh
    import bpy

    from cad.harness.base.blender import materials, modeling

    mesh = modeling.require_object_data(plate, bpy.types.Mesh)
    # The booleans bring the empty material slot of the cutters.
    mesh.materials.clear()
    for name, colour, roughness in _MATERIALS:
        mesh.materials.append(materials.solid(name, colour, roughness))
    change = COLOUR_CHANGE_Z_MM - plate.location.z

    bm = bmesh.new()
    bm.from_mesh(mesh)
    # Where two cuts meet in one corner the solver can leave two points microns apart.
    bmesh.ops.remove_doubles(
        bm, verts=list(cast(Iterable[bmesh.types.BMVert], bm.verts)), dist=_WELD_MM
    )
    bmesh.ops.bisect_plane(
        bm,
        geom=[
            *cast(Iterable[bmesh.types.BMVert], bm.verts),
            *cast(Iterable[bmesh.types.BMEdge], bm.edges),
            *cast(Iterable[bmesh.types.BMFace], bm.faces),
        ],
        dist=_WELD_MM,
        plane_co=(0.0, 0.0, change),
        plane_no=(0.0, 0.0, 1.0),
    )
    for face in cast(Iterable[bmesh.types.BMFace], bm.faces):
        middle = face.calc_center_median().z
        face.material_index = int(middle > change + _WELD_MM)
    bm.to_mesh(mesh)
    bm.free()
