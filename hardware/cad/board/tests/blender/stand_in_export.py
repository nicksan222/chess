"""Writes the stand-in board as a model file, in the shape KiCad exports its own.

Role: lets the whole way from the importer to the published files run before
`hardware/pcb` has exported the current board. The file has KiCad's structure: metres, the
origin in the middle of the board's underside, one node per part with its solids below it,
and the meshes of the board itself named after what they are.
"""

from __future__ import annotations

from math import radians
from pathlib import Path
from typing import cast

import bpy
from mathutils import Euler, Matrix, Vector

from cad.board.tests.stand_in_board import stand_in_snapshot
from cad.harness.base.blender import assembly, modeling
from cad.harness.base.blender.modeling import Prism
from cad.harness.base.pcb import PcbPart
from shared import dimensions as d
from shared.dimensions.layout_bodies import CONTRACT, Body, fixed_bodies
from shared.dimensions.shapes import Span

MODEL_FILE = "chess-board.glb"
PARTS_FILE = "pcb-components.json"

# The parts stand on solder, so none of them touches the board itself.
_SOLDER_MM = 0.01
_METRES = Matrix.Diagonal((0.001, 0.001, 0.001, 1.0))


def write_stand_in(directory: Path) -> None:
    """The model and the parts list that belongs to it, as `hardware/pcb` writes them."""
    snapshot = stand_in_snapshot()
    snapshot.write(directory / PARTS_FILE)
    scene = assembly.new_scene("Stand-in circuit board")
    # The exporter writes scene units as metres.
    scene.unit_settings.scale_length = 1.0
    board = modeling.new_collection("BOARD")
    _substrate(board)
    _marking(board)
    bodies = {body.name: body for body in fixed_bodies(CONTRACT)}
    for part in snapshot.parts:
        _part(part, bodies, board)
    bpy.context.view_layer.update()
    bpy.ops.export_scene.gltf(
        filepath=str(directory / MODEL_FILE), export_format="GLB", export_yup=True
    )


def _substrate(collection: bpy.types.Collection) -> None:
    """The bare board with its openings and the holes for screws."""
    past = d.BOOLEAN_THROUGH_OVERLAP_MM
    thickness = (0.0, d.PCB_THICKNESS_MM)
    through = (-past, d.PCB_THICKNESS_MM + past)
    board = modeling.upright_solid(
        "chess-board_PCB", Prism(_on_pcb(d.PCB_OUTLINE_MM), thickness), collection
    )
    holes = (
        *(
            Prism(_on_pcb(opening), through, d.PCB_OPENING_CORNER_RADIUS_MM)
            for opening in (d.PCB_SCREEN_OPENING_MM, d.PCB_PI_OPENING_MM)
        ),
        *(
            Prism(
                d.Circle(x, y - d.PCB_CENTER_OFFSET_Y_MM, diameter / 2.0),
                through,
            )
            for diameter, places in (
                (d.PCB_MOUNTING_HOLE_DIAMETER_MM, d.PCB_SUPPORT_POSITIONS_MM),
                (d.PI_SPACER_HOLE_DIAMETER_MM, d.PI_SPACER_POSITIONS_MM),
            )
            for x, y in places
        ),
    )
    modeling.cut_prisms(board, holes, "Board_Opening", collection)
    _in_metres(board)


def _marking(collection: bpy.types.Collection) -> None:
    """One sheet of printing, which is no body for the fit check."""
    top = d.PCB_THICKNESS_MM
    sheet = modeling.upright_solid(
        "chess-board_silkscreen",
        Prism(d.Rect.centred((0.0, 0.0), (30.0, 5.0)), (top, top + _SOLDER_MM)),
        collection,
    )
    _in_metres(sheet)


def _part(
    part: PcbPart, bodies: dict[str, Body], collection: bpy.types.Collection
) -> None:
    """A node at the part's place, turned like the part, with its solids below it."""
    x, y = part.position_mm
    node = bpy.data.objects.new(part.reference, None)  # pyright: ignore[reportArgumentType]
    node.location = Vector((x, y - d.PCB_CENTER_OFFSET_Y_MM, 0.0)) / 1000.0
    node.rotation_euler = Euler((0.0, 0.0, radians(part.rotation_degrees)))
    collection.objects.link(node)
    width, depth, height = part.body_mm
    name = f"{part.reference} "
    known = [body for key, body in bodies.items() if key.startswith(name)]
    round_part = any(isinstance(body.shape, d.Circle) for body in known)
    outline = (
        d.Circle(0.0, 0.0, width / 2.0)
        if round_part
        else d.Rect.centred((0.0, 0.0), (width, depth))
    )
    solids = [Prism(outline, _on_face(height, bottom=part.bottom))]
    # Soldered pins stand out of the other face.
    for tails in (body for body in known if body.name.endswith("tails")):
        solids.append(
            Prism(
                _turned_back(tails.outline, part),
                _on_face(tails.z_mm[1] - tails.z_mm[0], bottom=not part.bottom),
            )
        )
    for solid in solids:
        body = modeling.upright_solid("Body", solid, collection)
        _in_metres(body)
        body.parent = node


def _on_pcb(rect: d.Rect) -> d.Rect:
    """Board coordinates seen from the middle of the circuit board."""
    y = d.PCB_CENTER_OFFSET_Y_MM
    return d.Rect(rect.x0, rect.x1, rect.y0 - y, rect.y1 - y)


def _turned_back(rect: d.Rect, part: PcbPart) -> d.Rect:
    """A rectangle on the board as the part itself sees it."""
    to_part = Matrix.Rotation(radians(-part.rotation_degrees), 3, "Z")
    x, y = part.position_mm
    corners = [
        cast(Vector, to_part @ Vector((corner_x - x, corner_y - y, 0.0)))
        for corner_x, corner_y in ((rect.x0, rect.y0), (rect.x1, rect.y1))
    ]
    (ax, ay, _), (bx, by, _) = corners
    return d.Rect(min(ax, bx), max(ax, bx), min(ay, by), max(ay, by))


def _on_face(height: float, *, bottom: bool) -> Span:
    if bottom:
        return (-height - _SOLDER_MM, -_SOLDER_MM)
    face = d.PCB_THICKNESS_MM + _SOLDER_MM
    return (face, face + height)


def _in_metres(part: bpy.types.Object) -> None:
    modeling.require_object_data(part, bpy.types.Mesh).transform(_METRES)
