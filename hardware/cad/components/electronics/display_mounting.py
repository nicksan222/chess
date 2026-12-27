"""What holds the screen on its four posts: screws from below, washers and shims."""

from __future__ import annotations

from shared import dimensions as d
from shared.components import SCREEN_SCREW, SCREEN_SHIM
from shared.components.screen_screw import (
    SCREEN_SCREW_HEAD_HEIGHT_MM,
    SCREEN_SCREW_LENGTH_MM,
    SCREEN_SCREW_THREAD_DIAMETER_MM,
)
from shared.components.screen_washer import (
    SCREEN_WASHER_DIAMETER_MM,
    SCREEN_WASHER_THICKNESS_MM,
)

from . import references
from .appearance import STEEL
from .fasteners import Fasteners, Turned
from .screw_shapes import from_below, ring, socket_head

# Room for the thread; the washer's hole is not in the contract.
_LOOSE_HOLE_MM = SCREEN_SCREW_THREAD_DIAMETER_MM + 0.2
_WASHER_BOTTOM_Z_MM = d.SCREEN_POST_COUNTERBORE_DEPTH_MM - SCREEN_WASHER_THICKNESS_MM


class DisplayMounting(Fasteners):
    """The shims are drawn as one ring of the nominal stack."""

    places = d.SCREEN_POST_POSITIONS_MM
    stack = (
        Turned(
            "Screen_Screw",
            from_below(
                socket_head(
                    SCREEN_SCREW_THREAD_DIAMETER_MM,
                    SCREEN_SCREW_LENGTH_MM,
                    (SCREEN_SCREW.require_body_mm()[0], SCREEN_SCREW_HEAD_HEIGHT_MM),
                )
            ),
            _WASHER_BOTTOM_Z_MM,
            STEEL,
        ),
        Turned(
            "Screen_Washer",
            ring(SCREEN_WASHER_DIAMETER_MM, _LOOSE_HOLE_MM, SCREEN_WASHER_THICKNESS_MM),
            _WASHER_BOTTOM_Z_MM,
            STEEL,
        ),
        Turned(
            "Screen_Shims",
            ring(
                SCREEN_SHIM.require_body_mm()[0], _LOOSE_HOLE_MM, d.SCREEN_SHIM_STACK_MM
            ),
            d.SCREEN_POST_TOP_Z_MM,
            STEEL,
        ),
    )

    def __init__(self) -> None:
        super().__init__(references.DISPLAY_MOUNTING)
