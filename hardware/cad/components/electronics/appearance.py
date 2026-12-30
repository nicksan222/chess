"""Colours of the bought parts, and what the fit check has to know about them.

The colours make pictures readable; they specify no purchased finish.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import bpy


@dataclass(frozen=True, slots=True)
class Finish:
    """One material of the bought parts."""

    name: str
    colour: tuple[float, float, float]
    roughness: float
    metallic: float = 0.0


STEEL = Finish("Stainless steel", (0.62, 0.62, 0.60), 0.28, 1.0)
BRASS = Finish("Brass", (0.78, 0.57, 0.24), 0.3, 1.0)
SOCKET_METAL = Finish("Plated socket shell", (0.70, 0.71, 0.72), 0.35, 1.0)
BLACK_PLASTIC = Finish("Black plastic", (0.02, 0.02, 0.022), 0.42)
WHITE_PLASTIC = Finish("White plastic", (0.80, 0.80, 0.77), 0.45)
RUBBER = Finish("Black rubber", (0.015, 0.015, 0.015), 0.85)
AMBER_FILM = Finish("Amber film", (0.45, 0.18, 0.02), 0.35)
FILM = Finish("White diffusion film", (0.90, 0.91, 0.92), 0.6)
PI_BOARD = Finish("Raspberry Pi circuit board", (0.02, 0.20, 0.07), 0.4)
SCREEN_BOARD = Finish("Screen circuit board", (0.02, 0.06, 0.20), 0.4)


def dress(
    part: bpy.types.Object, owner: str, finish: Finish, *, mates: Sequence[str] = ()
) -> bpy.types.Object:
    """Colour a part and name the bought product it belongs to.

    Solids of one product may touch each other. `mates` are the products it is joined
    with; every other overlap is an error.
    """
    import bpy

    from cad.harness.base.blender import materials, modeling

    material = bpy.data.materials.get(finish.name) or materials.solid(
        finish.name, (*finish.colour, 1.0), finish.roughness, finish.metallic
    )
    mesh = modeling.require_object_data(part, bpy.types.Mesh)
    mesh.materials.clear()
    mesh.materials.append(material)
    part["physical_reference"] = owner
    if mates:
        part["fit_mates"] = list(mates)
    return part


def keep_clear(
    part: bpy.types.Object, owner: str, *, mates: Sequence[str] = ()
) -> bpy.types.Object:
    """A space that must stay empty: seen by the fit check, not by the camera."""
    part["physical_reference"] = owner
    part["fit_mates"] = list(mates)
    part["purpose"] = "Reserved space, no material"
    part.hide_render = True
    part.display_type = "WIRE"
    return part
