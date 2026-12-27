"""Where the touchscreen lies, what holds it, and where its cable hangs.

Role: turns the module's own drawing (`components/touchscreen.py`) into board
coordinates. The screen lies in the control strip with its long side along X and its
cable slot towards the Pi. Four posts on the case floor carry it, so a finger never
presses on the circuit board; shims on the posts set the height of the glass.
"""

from shared.components.screen_screw import SCREEN_SCREW_LENGTH_MM
from shared.components.screen_washer import SCREEN_WASHER_THICKNESS_MM
from shared.components.touchscreen import (
    TOUCHSCREEN_GLASS,
    TOUCHSCREEN_GLASS_CORNER_RADIUS_MM,
    TOUCHSCREEN_GLASS_FRONT_Z_MM,
    TOUCHSCREEN_STANDOFF_HEIGHT_MM,
    TOUCHSCREEN_STANDOFFS_MM,
    ModuleBox,
)

from .board import PANEL_STRIP_DEPTH_MM, PLAYING_SPAN_MM
from .shapes import Point, Rect
from .stack import CASE_HEIGHT_MM

SCREEN_CENTER_MM = (0.0, -(PLAYING_SPAN_MM + PANEL_STRIP_DEPTH_MM) / 2.0)
# The glass lies this far below the plate, so no edge stands proud.
SCREEN_GLASS_RECESS_MM = 0.1
SCREEN_GLASS_FRONT_Z_MM = CASE_HEIGHT_MM - SCREEN_GLASS_RECESS_MM
# Height of the back of the module's circuit board, where its own Z starts.
SCREEN_MODULE_BACK_Z_MM = SCREEN_GLASS_FRONT_Z_MM + TOUCHSCREEN_GLASS_FRONT_Z_MM

_GLASS_CENTRE_MM = (
    sum(TOUCHSCREEN_GLASS.x_mm) / 2.0,
    sum(TOUCHSCREEN_GLASS.y_mm) / 2.0,
)


def screen_on_board_xy(point_on_module: Point) -> Point:
    """Board XY of a point in the module's drawing.

    The glass is centred on the screen position. The drawing shows the back of the module,
    so its Y runs the other way when seen from the glass.
    """
    x, y = point_on_module
    return (
        SCREEN_CENTER_MM[0] + x - _GLASS_CENTRE_MM[0],
        SCREEN_CENTER_MM[1] - (y - _GLASS_CENTRE_MM[1]),
    )


def screen_on_board_rect(box: ModuleBox) -> Rect:
    """Board outline of one feature of the module."""
    x0, y1 = screen_on_board_xy((box.x_mm[0], box.y_mm[0]))
    x1, y0 = screen_on_board_xy((box.x_mm[1], box.y_mm[1]))
    return Rect(x0, x1, y0, y1)


def screen_on_board_z(box: ModuleBox) -> tuple[float, float]:
    """Lower and upper height of one feature of the module."""
    return (
        SCREEN_MODULE_BACK_Z_MM - box.z_mm[1],
        SCREEN_MODULE_BACK_Z_MM - box.z_mm[0],
    )


SCREEN_GLASS_MM = screen_on_board_rect(TOUCHSCREEN_GLASS)
SCREEN_GLASS_CORNER_RADIUS_MM = TOUCHSCREEN_GLASS_CORNER_RADIUS_MM

# Opening in the circuit board for the module's body and its rear connectors.
PCB_SCREEN_OPENING_MM = Rect(-46.0, 41.0, -229.1, -170.9)
PCB_OPENING_CORNER_RADIUS_MM = 1.5

# --- Posts ------------------------------------------------------------------
SCREEN_POST_POSITIONS_MM = tuple(
    screen_on_board_xy(standoff) for standoff in TOUCHSCREEN_STANDOFFS_MM
)
SCREEN_STANDOFF_END_Z_MM = SCREEN_MODULE_BACK_Z_MM - TOUCHSCREEN_STANDOFF_HEIGHT_MM
# Shim rings between post and standoff in the nominal stack: 0.5, 0.2, 0.2 and 0.1 mm.
SCREEN_SHIM_STACK_MM = 1.0
SCREEN_POST_TOP_Z_MM = SCREEN_STANDOFF_END_Z_MM - SCREEN_SHIM_STACK_MM
SCREEN_POST_DIAMETER_MM = 8.5
# Wider foot, which spreads the load of a finger on the floor.
SCREEN_POST_BASE_DIAMETER_MM = 11.0
SCREEN_POST_BASE_TOP_Z_MM = 6.0
# The hole leaves room to centre the glass in the plate before the screws are tightened.
SCREEN_POST_HOLE_DIAMETER_MM = 3.4
SCREEN_POST_COUNTERBORE_DIAMETER_MM = 6.6
SCREEN_POST_COUNTERBORE_DEPTH_MM = 3.2
SCREEN_SCREW_TIP_Z_MM = (
    SCREEN_POST_COUNTERBORE_DEPTH_MM
    - SCREEN_WASHER_THICKNESS_MM
    + SCREEN_SCREW_LENGTH_MM
)
SCREEN_SCREW_ENGAGEMENT_MM = SCREEN_SCREW_TIP_Z_MM - SCREEN_STANDOFF_END_Z_MM

# --- Cable ------------------------------------------------------------------
# Space under the board opening for the slack of the flat cable, between the module's slot
# and the connector on the circuit board. Nothing else may enter it.
SCREEN_CABLE_RESERVE_MM = Rect(32.0, 52.0, -204.8, -195.2)
SCREEN_CABLE_RESERVE_Z_MM = (7.0, 21.0)
