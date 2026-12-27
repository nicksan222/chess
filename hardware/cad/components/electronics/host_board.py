"""The Raspberry Pi, hanging head up from the socket under the circuit board.

Every group of parts is drawn as the box the contract reserves for it, so the fit check
holds for the real computer as far as the box does. The boxes are generous: they reach over
the mounting holes and a hair under the socket, so spacers and socket count as joined, as in
the shared collision model.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.outlines import circle, rounded_rectangle
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.dimensions.raspberry_pi import PiBox
from shared.electronics.base import ComponentReference

from . import references
from .appearance import (
    BLACK_PLASTIC,
    PI_BOARD,
    SOCKET_METAL,
    dress,
    keep_clear,
)

if TYPE_CHECKING:
    import bpy

# Of the Pi's circuit board, from its drawing.
_CORNER_RADIUS_MM = 3.0
_JOINED_WITH = (references.PI_MOUNTING, ComponentReference.HOST_GPIO_HEADER.value)


class HostBoard(Component):
    """Any supported Pi; the one in the kit unless another is asked for."""

    fit_check = True

    def __init__(self, model: d.PiModel = d.PI_REFERENCE_MODEL) -> None:
        super().__init__(references.HOST_BOARD)
        self.model = model
        self._boxes = (*model.parts, model.card)

    @property
    def object_names(self) -> tuple[str, ...]:
        return (
            self.reference,
            f"{self.reference}_Header",
            f"{self.reference}_Underside_Reserve",
            *(self._box_name(box) for box in self._boxes),
        )

    def _box_name(self, box: PiBox) -> str:
        return f"{self.reference}_{box.name.replace(' ', '_')}"

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
    ) -> tuple[bpy.types.Object, ...]:
        board, header, underside, *_ = self.object_names
        drawn = [
            dress(
                self._circuit_board(board, collection, construction),
                self.reference,
                PI_BOARD,
            ),
            dress(
                _header(header, collection),
                self.reference,
                BLACK_PLASTIC,
                mates=(ComponentReference.HOST_GPIO_HEADER.value,),
            ),
            # Solder joints and small parts end somewhere in here; the screws under the
            # mounting holes stand between them.
            keep_clear(
                self._underside(underside, collection),
                self.reference,
                mates=(references.PI_MOUNTING,),
            ),
        ]
        for box in self._boxes:
            part = solids.box(
                self._box_name(box),
                d.pi_on_board_rect(box, self.model),
                d.pi_on_board_z(box),
                collection,
            )
            finish = SOCKET_METAL if "USB" in box.name else BLACK_PLASTIC
            drawn.append(dress(part, self.reference, finish, mates=_JOINED_WITH))
        drawn[0]["purpose"] = self.model.name
        return tuple(drawn)

    def _circuit_board(
        self,
        name: str,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
    ) -> bpy.types.Object:
        from cad.harness.base.blender import modeling

        top = d.PI_TOP_FACE_Z_MM
        bottom = top - d.PI_BOARD_THICKNESS_MM
        board = solids.prism(
            name,
            rounded_rectangle(
                d.pi_on_board_rect(self.model.board_box, self.model), _CORNER_RADIUS_MM
            ),
            (bottom, top),
            collection,
        )
        past = d.BOOLEAN_THROUGH_OVERLAP_MM
        holes = [
            solids.prism(
                f"Cutter_Pi_Hole_{index}",
                circle(place, d.PI_SPACER_HOLE_DIAMETER_MM),
                (bottom - past, top + past),
                construction,
            )
            for index, place in enumerate(d.pi_spacer_positions(self.model))
        ]
        modeling.cut_batch(board, holes, "Pi mounting holes")
        return board

    def _underside(
        self, name: str, collection: bpy.types.Collection
    ) -> bpy.types.Object:
        bottom = d.PI_TOP_FACE_Z_MM - d.PI_BOARD_THICKNESS_MM
        return solids.box(
            name,
            d.pi_on_board_rect(self.model.board_box, self.model),
            (bottom - self.model.underside_depth_mm, bottom),
            collection,
        )


def _header(name: str, collection: bpy.types.Collection) -> bpy.types.Object:
    """The plastic strip of the pins; the pins themselves are inside the socket."""
    rows = 2
    size = (
        d.PI_HEADER_PIN_COUNT / rows * d.PI_HEADER_PITCH_MM,
        rows * d.PI_HEADER_PITCH_MM,
    )
    top = d.PI_TOP_FACE_Z_MM
    return solids.box(
        name,
        d.Rect.centred(d.PI_HEADER_CENTER_MM, size),
        (top, top + d.PI_MALE_HEADER_INSULATOR_MM),
        collection,
    )
