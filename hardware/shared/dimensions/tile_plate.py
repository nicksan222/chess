"""The plate that closes the case: squares, screen opening and fixings.

Role: the plate's own measurements, derived from the board so it always covers it with a
fixed overhang. One flat part carries the engraved playing area and frames the screen in
the control strip. `case.py` sizes the rebate from it, and
`hardware/cad/components/printable/tile_plate.py` generates the part. Every feature size is
chosen for FDM printing (nozzle widths, minimum walls), not for appearance.
"""

from shared.components.plate_screw import PLATE_SCREW_HEAD_HEIGHT_MM
from shared.components.touchscreen import (
    TOUCHSCREEN_HEADER_JOINTS,
    TOUCHSCREEN_PANEL_CABLES,
    TOUCHSCREEN_TOUCH_FLEX,
    ModuleBox,
)

from .board import PCB_OUTLINE_MM, PCB_SIZE_MM
from .screen import (
    SCREEN_GLASS_MM,
    SCREEN_POST_POSITIONS_MM,
    screen_on_board_rect,
)
from .shapes import Circle, Rect, Shape
from .stack import TILE_PLATE_THICKNESS_MM

# --- Outline ----------------------------------------------------------------
# The plate overhangs the board, so its edge rests on the case rim outboard of the board
# pocket, and the board can drop into the case before the plate goes on.
TILE_PLATE_PCB_OVERHANG_MM = 9.8
# Room on every side for a print that is 0.2 % too large in a case that is 0.2 % too small.
TILE_PLATE_GAP_PER_SIDE_MM = 0.9
TILE_PLATE_OUTLINE_MM = PCB_OUTLINE_MM.grown(TILE_PLATE_PCB_OVERHANG_MM)
TILE_PLATE_SIZE_MM = (
    PCB_SIZE_MM[0] + 2.0 * TILE_PLATE_PCB_OVERHANG_MM,
    PCB_SIZE_MM[1] + 2.0 * TILE_PLATE_PCB_OVERHANG_MM,
    TILE_PLATE_THICKNESS_MM,
)
TILE_PLATE_CENTER_Y_MM = TILE_PLATE_OUTLINE_MM.centre_mm[1]

# --- Control strip ----------------------------------------------------------
# 0.6 mm around the glass, whose corners are square.
TILE_PLATE_SCREEN_OPENING_MM = SCREEN_GLASS_MM.grown(0.6)
TILE_PLATE_SCREEN_OPENING_RADIUS_MM = 0.5


def _around(*boxes: ModuleBox) -> Rect:
    """The smallest rectangle around several features of the screen."""
    rects = [screen_on_board_rect(box) for box in boxes]
    return Rect(
        min(rect.x0 for rect in rects),
        max(rect.x1 for rect in rects),
        min(rect.y0 for rect in rects),
        max(rect.y1 for rect in rects),
    )


# The plate covers both ends of the module. From below it is hollowed out over whatever stands
# up there: the four screw heads, everything at the end with the pins, and deeper over the
# cable of the touch panel. The hollow at the pins is open towards the glass, because the
# cables that bend round the edge of the panel stand out further than the gap beside the glass.
# Shape seen from above, and depth. Every depth is a multiple of a 0.2 mm layer and leaves the
# wall that `validate_printable_minimums` asks for: 2.0, 1.6 and 1.2 mm.
TILE_PLATE_SCREEN_POCKETS_MM: tuple[tuple[Shape, float], ...] = (
    *((Circle(x, y, 4.0), 1.0) for x, y in SCREEN_POST_POSITIONS_MM),
    (_around(TOUCHSCREEN_HEADER_JOINTS, *TOUCHSCREEN_PANEL_CABLES).grown(1.1), 1.4),
    (screen_on_board_rect(TOUCHSCREEN_TOUCH_FLEX).grown(1.0), 1.8),
)
# The plate is thinner from below here, over the tall sockets of the full-size Pi models.
TILE_PLATE_PI_RELIEF_MM = Rect(65.4, 91.9, -235.5, -179.1)
TILE_PLATE_PI_RELIEF_DEPTH_MM = 1.0

# --- Playing area -----------------------------------------------------------
# The body prints dark and the last 0.4 mm light; the dark squares are recessed through
# that light skin, which is what draws the checkerboard.
TILE_PLATE_LIGHT_SKIN_MM = 0.4
TILE_PLATE_DARK_SQUARE_DEPTH_MM = TILE_PLATE_LIGHT_SKIN_MM
# LED pocket from below, with a supported roof around the open emitter window. The
# diffuser film sticks to that roof.
TILE_PLATE_LED_POCKET_MM = (6.2, 6.2, 1.0)
TILE_PLATE_DIFFUSER_SKIN_MM = TILE_PLATE_THICKNESS_MM - TILE_PLATE_LED_POCKET_MM[2]
TILE_PLATE_LED_WINDOW_MM = (4.6, 4.6)
TILE_PLATE_GROOVE_WIDTH_MM = 1.0
TILE_PLATE_GROOVE_DEPTH_MM = 1.0
# Square ring channels with full-height centre islands above the Hall sensors. Pieces have
# matching square ring feet, which locate them in position and orientation without a
# latch; they lift out freely.
TILE_PLATE_PIECE_SEAT_SIDE_MM = 18.0
TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM = 14.0
TILE_PLATE_PIECE_SEAT_DEPTH_MM = 1.0
PIECE_LOCATING_FOOT_SIDE_MM = 17.5
PIECE_LOCATING_FOOT_INNER_SIDE_MM = 14.5
PIECE_LOCATING_FOOT_HEIGHT_MM = 0.6
# Material left under the deepest cut of a dark square; the underside is flat elsewhere.
TILE_PLATE_THINNEST_SKIN_MM = 1.6

# --- Screws -----------------------------------------------------------------
# Every hole is a slot that points at the middle of the plate, and so is its recess: the
# plate may grow and shrink with temperature without bending.
TILE_PLATE_SCREW_SLOT_MM = (3.4, 5.0)
TILE_PLATE_SCREW_RECESS_MM = (6.2, 7.8, 1.7)
TILE_PLATE_SCREW_SEAT_MM = TILE_PLATE_THICKNESS_MM - TILE_PLATE_SCREW_RECESS_MM[2]
TILE_PLATE_SCREW_HEAD_TOP_BELOW_SURFACE_MM = (
    TILE_PLATE_SCREW_RECESS_MM[2] - PLATE_SCREW_HEAD_HEIGHT_MM
)
_SCREW_X_MM = 164.4
_SCREW_FRONT_Y_MM = -244.4
_SCREW_REAR_Y_MM = 164.4
# Corners and edge middles, plus two more on each long side: all on the case rim.
TILE_PLATE_SCREW_POSITIONS_MM = (
    (0.0, _SCREW_FRONT_Y_MM),
    (0.0, _SCREW_REAR_Y_MM),
    *(
        (x, y)
        for x in (-_SCREW_X_MM, _SCREW_X_MM)
        for y in (_SCREW_FRONT_Y_MM, -142.0, -40.0, 62.0, _SCREW_REAR_Y_MM)
    ),
)
