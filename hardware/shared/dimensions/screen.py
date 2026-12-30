"""Where the touchscreen lies, what holds it, and where its ribbon hangs.

Role: turns the module's own drawing (`components/touchscreen.py`) into board
coordinates. The screen lies in the control strip with its long side along X and its pins
at the left end, so that the picture stands upright for White. Its circuit board rests on
four posts of the case and is held by screws from above, so a finger never presses on our
circuit board. The posts reach up through the opening that lets the pins and the ribbon hang
down.
"""

from shared.components.touchscreen import (
    TOUCHSCREEN_CIRCUIT_BOARD,
    TOUCHSCREEN_GLASS,
    TOUCHSCREEN_GLASS_FRONT_Z_MM,
    TOUCHSCREEN_HOLES_MM,
    TOUCHSCREEN_PICTURE_CENTRE_MM,
    ModuleBox,
)

from .board import PANEL_STRIP_DEPTH_MM, PLAYING_SPAN_MM
from .shapes import Point, Rect
from .stack import CASE_HEIGHT_MM

SCREEN_CENTER_MM = (0.0, -(PLAYING_SPAN_MM + PANEL_STRIP_DEPTH_MM) / 2.0)
# The glass lies this far below the plate, so that no edge stands proud: the drawing allows
# 0.2 mm on the height of the module, and nothing adjusts it.
SCREEN_GLASS_RECESS_MM = 0.2
SCREEN_GLASS_FRONT_Z_MM = CASE_HEIGHT_MM - SCREEN_GLASS_RECESS_MM
# Height of the back of the module's circuit board, where its own Z starts.
SCREEN_MODULE_BACK_Z_MM = SCREEN_GLASS_FRONT_Z_MM + TOUCHSCREEN_GLASS_FRONT_Z_MM

_MODULE_CENTRE_MM = (
    sum(TOUCHSCREEN_CIRCUIT_BOARD.x_mm) / 2.0,
    sum(TOUCHSCREEN_CIRCUIT_BOARD.y_mm) / 2.0,
)


def screen_on_board_xy(point_on_module: Point) -> Point:
    """Board XY of a point of the module. Both are seen from the glass, so nothing turns."""
    x, y = point_on_module
    return (
        SCREEN_CENTER_MM[0] + x - _MODULE_CENTRE_MM[0],
        SCREEN_CENTER_MM[1] + y - _MODULE_CENTRE_MM[1],
    )


def screen_on_board_rect(box: ModuleBox) -> Rect:
    """Board outline of one feature of the module."""
    x0, y0 = screen_on_board_xy((box.x_mm[0], box.y_mm[0]))
    x1, y1 = screen_on_board_xy((box.x_mm[1], box.y_mm[1]))
    return Rect(x0, x1, y0, y1)


def screen_on_board_z(box: ModuleBox) -> tuple[float, float]:
    """Lower and upper height of one feature of the module."""
    return (
        SCREEN_MODULE_BACK_Z_MM - box.z_mm[1],
        SCREEN_MODULE_BACK_Z_MM - box.z_mm[0],
    )


SCREEN_GLASS_MM = screen_on_board_rect(TOUCHSCREEN_GLASS)
SCREEN_PICTURE_CENTRE_MM = screen_on_board_xy(TOUCHSCREEN_PICTURE_CENTRE_MM)

# Opening in our circuit board for the pins, the parts on the back and the four posts.
PCB_SCREEN_OPENING_MM = Rect(-51.0, 51.0, -230.0, -170.0)
PCB_OPENING_CORNER_RADIUS_MM = 1.5

# --- Posts ------------------------------------------------------------------
# The module lies on their tops, and a threaded insert in each takes a screw from above.
SCREEN_POST_POSITIONS_MM = tuple(
    screen_on_board_xy(hole) for hole in TOUCHSCREEN_HOLES_MM
)
SCREEN_POST_TOP_Z_MM = SCREEN_MODULE_BACK_Z_MM
SCREEN_POST_DIAMETER_MM = 8.0
# The lower part is so wide that a plug of the ribbon one pin off its place meets it: the
# module or the circuit board then does not go down.
SCREEN_POST_BASE_DIAMETER_MM = 10.6
SCREEN_POST_BASE_TOP_Z_MM = 20.4

# --- Ribbon -----------------------------------------------------------------
# Space under the board opening for the slack of the ribbon, between the pins of the module
# and those of our circuit board. Nothing else may enter it. It ends above the wires that
# leave the plug at J5.
SCREEN_CABLE_RESERVE_MM = Rect(-48.3, 38.3, -217.8, -182.2)
SCREEN_CABLE_RESERVE_Z_MM = (3.8, 21.0)
