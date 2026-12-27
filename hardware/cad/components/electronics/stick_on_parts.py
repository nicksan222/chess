"""Parts that are glued on: the feet under the case and the film over the LEDs."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.printable.board_case import FOOT_MARK_DEPTH_MM
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.components.led_diffuser import LED_DIFFUSER_SIDE_MM
from shared.components.rubber_foot import RUBBER_FOOT_DIAMETER_MM, RUBBER_FOOT_HEIGHT_MM

from . import references
from .appearance import FILM, RUBBER, dress
from .fasteners import Fasteners, Turned

if TYPE_CHECKING:
    import bpy

# Not in the contract, typical of adhesive diffusion film.
_FILM_THICKNESS_MM = 0.2
_FOOT_EDGE_MM = 0.8


def _foot_section() -> tuple[tuple[float, float], ...]:
    radius, low = RUBBER_FOOT_DIAMETER_MM / 2.0, -RUBBER_FOOT_HEIGHT_MM
    return (
        (0.0, low),
        (radius - _FOOT_EDGE_MM, low),
        (radius, low + _FOOT_EDGE_MM),
        (radius, 0.0),
        (0.0, 0.0),
    )


class RubberFeet(Fasteners):
    """Stuck into their marks; the board stands on them, clear of the hatch cover."""

    places = d.CASE_FOOT_POSITIONS_MM
    stack = (Turned("Rubber_Foot", _foot_section(), FOOT_MARK_DEPTH_MM, RUBBER),)

    def __init__(self) -> None:
        super().__init__(references.RUBBER_FEET)


class LedDiffusers(Component):
    """White film on the roof of every LED pocket in the plate."""

    def __init__(self) -> None:
        super().__init__(references.LED_DIFFUSERS)

    @property
    def object_names(self) -> tuple[str, ...]:
        return tuple(f"LED_Diffuser_{square.name}" for square in d.BOARD_SQUARES)

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
    ) -> tuple[bpy.types.Object, ...]:
        roof = d.TILE_PLATE_UNDERSIDE_Z_MM + d.TILE_PLATE_LED_POCKET_MM[2]
        film = solids.box(
            "LED_Diffuser",
            d.Rect.centred((0.0, 0.0), (LED_DIFFUSER_SIDE_MM, LED_DIFFUSER_SIDE_MM)),
            (roof - _FILM_THICKNESS_MM, roof),
            collection,
        )
        dress(film, self.reference, FILM)
        places = [
            (name, (*square.led_position_mm, 0.0))
            for name, square in zip(self.object_names, d.BOARD_SQUARES, strict=True)
        ]
        return solids.copies(film, places, collection)
