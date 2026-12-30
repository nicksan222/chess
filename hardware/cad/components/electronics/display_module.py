"""The bought touchscreen: glass, panel, circuit board, pins and the parts on its back."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.outlines import circle
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.components import TOUCHSCREEN
from shared.components.touchscreen import (
    TOUCHSCREEN_CIRCUIT_BOARD,
    TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM,
    TOUCHSCREEN_FIRST_PIN_MM,
    TOUCHSCREEN_GLASS,
    TOUCHSCREEN_GLASS_FRONT_Z_MM,
    TOUCHSCREEN_HEADER,
    TOUCHSCREEN_HEADER_JOINTS,
    TOUCHSCREEN_HOLE_DIAMETER_MM,
    TOUCHSCREEN_PANEL,
    TOUCHSCREEN_PANEL_CABLES,
    TOUCHSCREEN_PIN_COUNT,
    TOUCHSCREEN_PIN_PITCH_MM,
    TOUCHSCREEN_REAR_PARTS,
    TOUCHSCREEN_TOUCH_FLEX,
    ModuleBox,
)
from shared.dimensions.shapes import Point

from . import references
from .appearance import (
    AMBER_FILM,
    BLACK_PLASTIC,
    BRASS,
    SCREEN_BOARD,
    WHITE_PLASTIC,
    dress,
)
from .display_picture import show_menu
from .fasteners import Turned, repeated
from .screw_shapes import Section

if TYPE_CHECKING:
    import bpy

# The pins are the lowest point of the module. They are drawn round, 0.64 mm thick.
_PIN_END_MM = TOUCHSCREEN.require_body_mm()[2] + TOUCHSCREEN_GLASS_FRONT_Z_MM
_PIN_RADIUS_MM = 0.32
_PLASTIC_PARTS = {
    TOUCHSCREEN_PANEL: BLACK_PLASTIC,
    TOUCHSCREEN_HEADER: BLACK_PLASTIC,
    TOUCHSCREEN_TOUCH_FLEX: AMBER_FILM,
    **dict.fromkeys(TOUCHSCREEN_PANEL_CABLES, AMBER_FILM),
    **dict.fromkeys(TOUCHSCREEN_REAR_PARTS, WHITE_PLASTIC),
}


class DisplayModule(Component):
    """Every part is the box that the contract keeps for it; board and pins are shaped."""

    def __init__(self) -> None:
        super().__init__(references.DISPLAY_MODULE)

    @property
    def object_names(self) -> tuple[str, ...]:
        return (
            self.reference,
            f"{self.reference}_glass",
            *(self._part_name(box) for box in _PLASTIC_PARTS),
            *(
                f"{self.reference}_pin_{index}"
                for index in range(1, TOUCHSCREEN_PIN_COUNT + 1)
            ),
        )

    def _part_name(self, box: ModuleBox) -> str:
        return f"{self.reference}_{box.name.replace(' ', '_')}"

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
    ) -> tuple[bpy.types.Object, ...]:
        board = _circuit_board(self.reference, collection, construction)
        board["purpose"] = "Touchscreen with the menu of the board"
        glass = _box(self._part_name(TOUCHSCREEN_GLASS), TOUCHSCREEN_GLASS, collection)
        show_menu(glass)
        glass["physical_reference"] = self.reference
        pin = Turned(
            f"{self.reference}_pin",
            _pin_section(),
            d.SCREEN_MODULE_BACK_Z_MM,
            BRASS,
            mates=(references.DISPLAY_RIBBON,),
        )
        return (
            dress(board, self.reference, SCREEN_BOARD),
            glass,
            *(
                dress(_box(self._part_name(box), box, collection), self.reference, look)
                for box, look in _PLASTIC_PARTS.items()
            ),
            *repeated(pin, self.reference, _pin_places(), collection),
        )


def _box(
    name: str, box: ModuleBox, collection: bpy.types.Collection
) -> bpy.types.Object:
    return solids.box(
        name, d.screen_on_board_rect(box), d.screen_on_board_z(box), collection
    )


def _circuit_board(
    name: str, collection: bpy.types.Collection, construction: bpy.types.Collection
) -> bpy.types.Object:
    """The module's own circuit board with the four holes for its screws."""
    from cad.harness.base.blender import modeling

    board = _box(name, TOUCHSCREEN_CIRCUIT_BOARD, collection)
    bottom, top = d.screen_on_board_z(TOUCHSCREEN_CIRCUIT_BOARD)
    past = d.BOOLEAN_THROUGH_OVERLAP_MM
    holes = [
        solids.prism(
            f"Cutter_Screen_Hole_{index}",
            circle(place, TOUCHSCREEN_HOLE_DIAMETER_MM),
            (bottom - past, top + past),
            construction,
        )
        for index, place in enumerate(d.SCREEN_POST_POSITIONS_MM)
    ]
    modeling.cut_batch(board, holes, "Screen mounting holes")
    return board


def _pin_places() -> list[Point]:
    """From pin 1 at the rear edge of the board towards the front."""
    x, y = TOUCHSCREEN_FIRST_PIN_MM
    return [
        d.screen_on_board_xy((x, y - index * TOUCHSCREEN_PIN_PITCH_MM))
        for index in range(TOUCHSCREEN_PIN_COUNT)
    ]


def _pin_section() -> Section:
    """One pin with its cone of solder on the front, seen from the back of the module."""
    joints = TOUCHSCREEN_HEADER_JOINTS
    row = (TOUCHSCREEN_PIN_COUNT - 1) * TOUCHSCREEN_PIN_PITCH_MM
    solder = (joints.y_mm[1] - joints.y_mm[0] - row) / 2.0
    front, tip = -TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM, -joints.z_mm[0]
    return (
        (0.0, -_PIN_END_MM),
        (_PIN_RADIUS_MM, -_PIN_END_MM),
        (_PIN_RADIUS_MM, front),
        (solder, front),
        (_PIN_RADIUS_MM, tip),
        (0.0, tip),
    )
