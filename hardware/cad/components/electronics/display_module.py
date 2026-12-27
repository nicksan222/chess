"""The bought touchscreen: glass, circuit board, rear connectors and standoffs."""

from __future__ import annotations

from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.outlines import rounded_rectangle
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.components.screen_screw import SCREEN_SCREW_THREAD_DIAMETER_MM
from shared.components.touchscreen import (
    TOUCHSCREEN_BODY,
    TOUCHSCREEN_GLASS,
    TOUCHSCREEN_REAR_PARTS,
    TOUCHSCREEN_STANDOFF_DIAMETER_MM,
    TOUCHSCREEN_STANDOFF_HEIGHT_MM,
    ModuleBox,
)

from . import references
from .appearance import BRASS, SCREEN_BOARD, WHITE_PLASTIC, dress
from .display_picture import show_menu
from .fasteners import Turned, repeated
from .screw_shapes import ring

if TYPE_CHECKING:
    import bpy


class DisplayModule(Component):
    fit_check = True

    def __init__(self) -> None:
        super().__init__(references.DISPLAY_MODULE)

    @property
    def object_names(self) -> tuple[str, ...]:
        return (
            self.reference,
            f"{self.reference}_Glass",
            *(self._rear_name(box) for box in TOUCHSCREEN_REAR_PARTS),
            *(
                f"{self.reference}_Standoff_{index}"
                for index in range(1, len(d.SCREEN_POST_POSITIONS_MM) + 1)
            ),
        )

    def _rear_name(self, box: ModuleBox) -> str:
        """Without dots, which Blender uses to number doubled names."""
        plain = "".join(c if c.isalnum() else "_" for c in box.name)
        return f"{self.reference}_{plain}"

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
        palette: dict[str, bpy.types.Material],
    ) -> tuple[bpy.types.Object, ...]:
        body = _box(self.reference, TOUCHSCREEN_BODY, collection)
        body["purpose"] = "Touchscreen with the menu of the board"
        glass = solids.prism(
            f"{self.reference}_Glass",
            rounded_rectangle(d.SCREEN_GLASS_MM, d.SCREEN_GLASS_CORNER_RADIUS_MM),
            d.screen_on_board_z(TOUCHSCREEN_GLASS),
            collection,
        )
        show_menu(glass)
        glass["physical_reference"] = self.reference
        standoff = Turned(
            f"{self.reference}_Standoff",
            ring(
                TOUCHSCREEN_STANDOFF_DIAMETER_MM,
                SCREEN_SCREW_THREAD_DIAMETER_MM,
                TOUCHSCREEN_STANDOFF_HEIGHT_MM,
            ),
            d.SCREEN_STANDOFF_END_Z_MM,
            BRASS,
        )
        standoffs = repeated(
            standoff, self.reference, d.SCREEN_POST_POSITIONS_MM, collection
        )
        # The thread of the mounting screws ends in the standoffs.
        for part in standoffs:
            part["fit_mates"] = [references.DISPLAY_MOUNTING]
        return (
            dress(body, self.reference, SCREEN_BOARD),
            glass,
            *(
                dress(
                    _box(self._rear_name(box), box, collection),
                    self.reference,
                    WHITE_PLASTIC,
                )
                for box in TOUCHSCREEN_REAR_PARTS
            ),
            *standoffs,
        )


def _box(
    name: str, box: ModuleBox, collection: bpy.types.Collection
) -> bpy.types.Object:
    return solids.box(
        name, d.screen_on_board_rect(box), d.screen_on_board_z(box), collection
    )
