"""Four hexagon spacers between the two boards, with a screw at each end."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.outlines import hexagon
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.components import PI_SPACER, PI_SPACER_SCREW
from shared.components.pi_spacer import PI_SPACER_LENGTH_MM
from shared.components.pi_spacer_screw import (
    PI_SPACER_SCREW_HEAD_DIAMETER_MM,
    PI_SPACER_SCREW_HEAD_HEIGHT_MM,
)

from . import references
from .appearance import BRASS, STEEL, dress
from .fasteners import Turned, repeated
from .screw_shapes import button_head, from_below

if TYPE_CHECKING:
    import bpy

_THREAD_MM = 2.5
_SCREW = button_head(
    _THREAD_MM,
    PI_SPACER_SCREW.require_body_mm()[2] - PI_SPACER_SCREW_HEAD_HEIGHT_MM,
    (PI_SPACER_SCREW_HEAD_DIAMETER_MM, PI_SPACER_SCREW_HEAD_HEIGHT_MM),
)


class PiMounting(Component):
    """Stands on the mounting holes of the fitted Pi."""

    fit_check = True

    def __init__(self, model: d.PiModel = d.PI_REFERENCE_MODEL) -> None:
        super().__init__(references.PI_MOUNTING)
        self.places = d.pi_spacer_positions(model)

    @property
    def object_names(self) -> tuple[str, ...]:
        return tuple(
            f"{kind}_{index}"
            for kind in ("Pi_Spacer", "Pi_Upper_Screw", "Pi_Lower_Screw")
            for index in range(1, len(self.places) + 1)
        )

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
        palette: dict[str, bpy.types.Material],
    ) -> tuple[bpy.types.Object, ...]:
        top = d.PCB_UNDERSIDE_Z_MM
        spacer = solids.prism(
            "Pi_Spacer",
            hexagon((0.0, 0.0), PI_SPACER.require_body_mm()[0]),
            (top - PI_SPACER_LENGTH_MM, top),
            collection,
        )
        dress(spacer, self.reference, BRASS)
        screws = (
            Turned("Pi_Upper_Screw", _SCREW, d.PCB_TOP_Z_MM, STEEL),
            Turned(
                "Pi_Lower_Screw",
                from_below(_SCREW),
                d.PI_TOP_FACE_Z_MM - d.PI_BOARD_THICKNESS_MM,
                STEEL,
            ),
        )
        return (
            *solids.copies(
                spacer,
                [
                    (f"Pi_Spacer_{index}", (*place, 0.0))
                    for index, place in enumerate(self.places, 1)
                ],
                collection,
            ),
            *(
                part
                for kind in screws
                for part in repeated(kind, self.reference, self.places, collection)
            ),
        )
