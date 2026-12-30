"""Screws, washers and inserts of the circuit board, the screen, the plate and the hatch."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from cad.components import solids
from cad.components.printable.board_case import BoardCase
from cad.harness.base.component import Component
from shared import dimensions as d
from shared.components import PCB_SCREW, THREADED_INSERT
from shared.components.pcb_screw import (
    PCB_SCREW_HEAD_HEIGHT_MM,
    PCB_SCREW_LENGTH_MM,
    PCB_SCREW_THREAD_DIAMETER_MM,
)
from shared.components.pcb_washer import (
    PCB_WASHER_DIAMETER_MM,
    PCB_WASHER_HOLE_DIAMETER_MM,
    PCB_WASHER_THICKNESS_MM,
)
from shared.components.plate_screw import (
    PLATE_SCREW_HEAD_DIAMETER_MM,
    PLATE_SCREW_HEAD_HEIGHT_MM,
    PLATE_SCREW_LENGTH_MM,
)
from shared.components.threaded_insert import INSERT_LENGTH_MM
from shared.components.touchscreen import TOUCHSCREEN_CIRCUIT_BOARD
from shared.dimensions.shapes import Point

from . import references
from .appearance import BRASS, STEEL, Finish, dress
from .screw_shapes import Section, button_head, from_below, ring, socket_head

if TYPE_CHECKING:
    import bpy

_M3_MM = PCB_SCREW_THREAD_DIAMETER_MM
_INSERT = ring(THREADED_INSERT.require_body_mm()[0], _M3_MM, INSERT_LENGTH_MM)
_IN_THE_CASE = (BoardCase().reference,)


@dataclass(frozen=True, slots=True)
class Turned:
    """One kind of round part: its name, section, height and material."""

    name: str
    section: Section
    z_mm: float
    finish: Finish
    # The products it is joined with: an insert is wider than its hole in the case.
    mates: tuple[str, ...] = ()


class Fasteners(Component):
    """The same stack of round parts at several places."""

    stack: tuple[Turned, ...] = ()
    places: tuple[Point, ...] = ()

    @property
    def object_names(self) -> tuple[str, ...]:
        return tuple(
            f"{kind.name}_{index}"
            for kind in self.stack
            for index in range(1, len(self.places) + 1)
        )

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
    ) -> tuple[bpy.types.Object, ...]:
        return tuple(
            part
            for kind in self.stack
            for part in repeated(kind, self.reference, self.places, collection)
        )


def repeated(
    kind: Turned,
    owner: str,
    places: Sequence[Point],
    collection: bpy.types.Collection,
) -> tuple[bpy.types.Object, ...]:
    """One kind of round part at every place, numbered from 1."""
    original = solids.turned(kind.name, kind.section, collection)
    dress(original, owner, kind.finish, mates=kind.mates)
    return solids.copies(
        original,
        [
            (f"{kind.name}_{index}", (*place, kind.z_mm))
            for index, place in enumerate(places, 1)
        ],
        collection,
    )


def _plate_screw() -> Section:
    return button_head(
        _M3_MM,
        PLATE_SCREW_LENGTH_MM,
        (PLATE_SCREW_HEAD_DIAMETER_MM, PLATE_SCREW_HEAD_HEIGHT_MM),
    )


class BoardFasteners(Fasteners):
    """Hold the circuit board on the bosses; the screw heads also carry the plate."""

    places = d.PCB_SUPPORT_POSITIONS_MM
    stack = (
        Turned(
            "Board_Screw",
            socket_head(
                _M3_MM,
                PCB_SCREW_LENGTH_MM,
                (PCB_SCREW.require_body_mm()[0], PCB_SCREW_HEAD_HEIGHT_MM),
            ),
            d.PCB_TOP_Z_MM + PCB_WASHER_THICKNESS_MM,
            STEEL,
        ),
        Turned(
            "Board_Washer",
            ring(
                PCB_WASHER_DIAMETER_MM,
                PCB_WASHER_HOLE_DIAMETER_MM,
                PCB_WASHER_THICKNESS_MM,
            ),
            d.PCB_TOP_Z_MM,
            STEEL,
        ),
        Turned(
            "Board_Insert",
            _INSERT,
            d.PCB_UNDERSIDE_Z_MM - INSERT_LENGTH_MM,
            BRASS,
            mates=_IN_THE_CASE,
        ),
    )

    def __init__(self) -> None:
        super().__init__(references.BOARD_FASTENERS)


class ScreenFasteners(Fasteners):
    """Hold the screen on its four posts, driven in from above."""

    places = d.SCREEN_POST_POSITIONS_MM
    stack = (
        Turned(
            "Screen_Screw",
            _plate_screw(),
            d.screen_on_board_z(TOUCHSCREEN_CIRCUIT_BOARD)[1],
            STEEL,
        ),
        Turned(
            "Screen_Insert",
            _INSERT,
            d.SCREEN_POST_TOP_Z_MM - INSERT_LENGTH_MM,
            BRASS,
            mates=_IN_THE_CASE,
        ),
    )

    def __init__(self) -> None:
        super().__init__(references.SCREEN_FASTENERS)


class PlateFasteners(Fasteners):
    """Hold the plate on the rim of the case."""

    places = d.TILE_PLATE_SCREW_POSITIONS_MM
    stack = (
        Turned(
            "Plate_Screw",
            _plate_screw(),
            d.TILE_PLATE_UNDERSIDE_Z_MM + d.TILE_PLATE_SCREW_SEAT_MM,
            STEEL,
        ),
        Turned(
            "Plate_Insert",
            _INSERT,
            d.TILE_PLATE_UNDERSIDE_Z_MM - INSERT_LENGTH_MM,
            BRASS,
            mates=_IN_THE_CASE,
        ),
    )

    def __init__(self) -> None:
        super().__init__(references.PLATE_FASTENERS)


class HatchFasteners(Fasteners):
    """Hold the cover under the memory card, driven in from below."""

    places = d.CASE_HATCH_SCREW_POSITIONS_MM
    stack = (
        Turned(
            "Hatch_Screw",
            from_below(_plate_screw()),
            -d.CASE_HATCH_COVER_THICKNESS_MM,
            STEEL,
        ),
        Turned("Hatch_Insert", _INSERT, 0.0, BRASS, mates=_IN_THE_CASE),
    )

    def __init__(self) -> None:
        super().__init__(references.HATCH_FASTENERS)
