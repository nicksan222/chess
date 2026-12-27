"""The case: outline, supports, wall openings, floor hatch, vents and feet.

Role: the open tub's measurements, derived from the board and the plate so a change there
propagates. Board coordinates (origin at the playing-area centre, Y up, the control strip
and the front wall at -Y), Z from the outside of the case floor. `layout_model.py` and
`validation.py` check that the pieces fit each other; `hardware/cad` generates the case
from these values.
"""

from shared.components.pcb_screw import PCB_SCREW_THREAD_DIAMETER_MM
from shared.components.pcb_washer import (
    PCB_WASHER_DIAMETER_MM,
    PCB_WASHER_HOLE_DIAMETER_MM,
)
from shared.components.power_switch import (
    ROCKER_BODY_MM,
    ROCKER_CUTOUT_MM,
    ROCKER_PANEL_RANGE_MM,
    ROCKER_TERMINAL_LENGTH_MM,
)
from shared.components.threaded_insert import INSERT_HOLE_DIAMETER_MM

from .board import PCB_CENTER_OFFSET_Y_MM, PCB_OUTLINE_MM
from .shapes import Rect
from .stack import CASE_FLOOR_MM, CASE_HEIGHT_MM, PCB_UNDERSIDE_Z_MM
from .strip import USB_C_CENTER_X_MM
from .tile_plate import TILE_PLATE_GAP_PER_SIDE_MM, TILE_PLATE_OUTLINE_MM

# --- Outline ----------------------------------------------------------------
# The board drops straight into a pocket and rests on a ledge under its edge; the plate
# closes the top. 13 mm of frame hold the ledge, the plate screws and the rim.
CASE_FRAME_WIDTH_MM = 13.0
CASE_OUTLINE_MM = PCB_OUTLINE_MM.grown(CASE_FRAME_WIDTH_MM)
CASE_WIDTH_MM, CASE_DEPTH_MM = CASE_OUTLINE_MM.size_mm
CASE_OUTER_SIZE_MM = (CASE_WIDTH_MM, CASE_DEPTH_MM, CASE_HEIGHT_MM)
CASE_CENTER_OFFSET_Y_MM = PCB_CENTER_OFFSET_Y_MM
CASE_OUTER_RADIUS_MM = 2.2
# Room for a print that is 0.2 % too small around a board that is 0.2 mm too large.
PCB_POCKET_CLEARANCE_MM = 0.7
PCB_POCKET_OUTLINE_MM = PCB_OUTLINE_MM.grown(PCB_POCKET_CLEARANCE_MM)
PCB_POCKET_SIZE_MM = PCB_POCKET_OUTLINE_MM.size_mm
# The board has square corners, so the pocket has them too.
PCB_POCKET_RADIUS_MM = 0.0
# How far the ledge reaches in under the centred board edge.
CASE_PCB_LEDGE_OVERLAP_MM = 2.5
CASE_CAVITY_OUTLINE_MM = PCB_OUTLINE_MM.grown(-CASE_PCB_LEDGE_OVERLAP_MM)
CASE_CAVITY_SIZE_MM = CASE_CAVITY_OUTLINE_MM.size_mm
# The plate rests on a rim outboard of the board pocket, and its screws land there.
CASE_PLATE_REBATE_OUTLINE_MM = TILE_PLATE_OUTLINE_MM.grown(TILE_PLATE_GAP_PER_SIDE_MM)
CASE_PLATE_REBATE_MM = CASE_PLATE_REBATE_OUTLINE_MM.size_mm
# Outer wall beside the plate, the thinnest wall of the case.
CASE_RIM_WALL_MM = CASE_PLATE_REBATE_OUTLINE_MM.x0 - CASE_OUTLINE_MM.x0

# --- Threaded inserts -------------------------------------------------------
# One size of brass insert in every blind hole: bosses, rim and hatch.
CASE_INSERT_HOLE_DIAMETER_MM = INSERT_HOLE_DIAMETER_MM
CASE_INSERT_HOLE_DEPTH_MM = 8.0

# --- Board supports ---------------------------------------------------------
# A 320 mm board bends on its edges alone, so bosses stand on the grid lines, between the
# LEDs and sensors, and at four free places of the control strip. Their screw heads also
# carry the middle of the plate.
PCB_SUPPORT_BOSS_DIAMETER_MM = 7.6
PCB_SUPPORT_GRID_OFFSETS_MM = (-120.0, -40.0, 40.0, 120.0)
PCB_SUPPORT_STRIP_POSITIONS_MM = (
    (-144.0, -200.0),
    (-62.0, -196.0),
    (58.0, -215.0),
    (110.0, -170.0),
)
PCB_SUPPORT_POSITIONS_MM = (
    *((x, y) for y in PCB_SUPPORT_GRID_OFFSETS_MM for x in PCB_SUPPORT_GRID_OFFSETS_MM),
    *PCB_SUPPORT_STRIP_POSITIONS_MM,
)
PCB_MOUNTING_HOLE_DIAMETER_MM = 4.2
# How far from the hole centre a washer can reach: its own radius, the screw at the edge
# of the board's hole, and the washer at the edge of the screw.
PCB_WASHER_REACH_MM = (
    PCB_WASHER_DIAMETER_MM
    + (PCB_MOUNTING_HOLE_DIAMETER_MM - PCB_SCREW_THREAD_DIAMETER_MM)
    + (PCB_WASHER_HOLE_DIAMETER_MM - PCB_SCREW_THREAD_DIAMETER_MM)
) / 2.0
# No tracks, vias or ground fill on the top side within this radius: the washer is steel.
PCB_SCREW_COPPER_KEEPOUT_RADIUS_MM = 5.5

# --- Front wall: rocker -----------------------------------------------------
# The rocker snaps into a thin panel: the wall is pocketed from inside. A printed hole
# closes up, so each side of the maker's cutout gets a small allowance.
CASE_ROCKER_CUTOUT_MM = ROCKER_CUTOUT_MM
CASE_ROCKER_PANEL_RANGE_MM = ROCKER_PANEL_RANGE_MM
CASE_ROCKER_PRINT_ALLOWANCE_MM = 0.1
CASE_ROCKER_APERTURE_MM = (
    CASE_ROCKER_CUTOUT_MM[0] + 2.0 * CASE_ROCKER_PRINT_ALLOWANCE_MM,
    CASE_ROCKER_CUTOUT_MM[1] + 2.0 * CASE_ROCKER_PRINT_ALLOWANCE_MM,
)
CASE_ROCKER_APERTURE_CENTER_X_MM = -110.0
CASE_ROCKER_APERTURE_CENTER_Z_MM = 11.0
CASE_ROCKER_PANEL_THICKNESS_MM = 1.6
CASE_ROCKER_POCKET_MARGIN_MM = 2.5
CASE_ROCKER_POCKET_WIDTH_MM = (
    CASE_ROCKER_APERTURE_MM[0] + 2.0 * CASE_ROCKER_POCKET_MARGIN_MM
)
# The pocket ends 2.5 mm under the board ledge, which stays that thick above it.
CASE_ROCKER_POCKET_Z_MM = (CASE_FLOOR_MM, PCB_UNDERSIDE_Z_MM - 2.5)
# Room for the snap-in latches between the cutout and the pocket.
CASE_ROCKER_LATCH_MARGIN_MM = 1.3
# Depths from the outer face of the wall: the switch with its tabs, then the push-on
# sockets of its lead and their bend.
CASE_ROCKER_BODY_DEPTH_MM = ROCKER_BODY_MM[2] + ROCKER_TERMINAL_LENGTH_MM
CASE_ROCKER_BAY_DEPTH_MM = 50.5

# --- Front wall: USB-C and air outlets ---------------------------------------
# Wide enough for the plug's own body, which reaches into the wall. X and Z ranges.
CASE_USB_OPENING_X_MM = (USB_C_CENTER_X_MM - 7.5, USB_C_CENTER_X_MM + 7.5)
CASE_USB_OPENING_Z_MM = (14.95, 24.45)
# None between them: the 40-pin socket stands 3 mm behind the wall there.
CASE_OUTLET_SLOTS_X_MM = ((48.0, 66.0), (150.0, 157.0))
CASE_OUTLET_SLOT_Z_MM = (6.0, 18.0)

# --- Floor: card hatch ------------------------------------------------------
# The microSD card leaves towards +X into a pocket in the wall, then down. The pocket is
# as deep as the wall allows, so the card clears the Pi with half a millimetre to spare.
CASE_HATCH_OPENING_MM = Rect(141.0, 171.0, -229.5, -200.5)
CASE_CARD_POCKET_Z_MM = (CASE_FLOOR_MM, 13.5)
# The ledge is cut away above the card, so its tip cannot catch while the board goes in.
CASE_CARD_LEDGE_CUT_MM = Rect(157.5, 160.7, -230.0, -200.0)
CASE_CARD_LEDGE_CUT_Z_MM = (CASE_CARD_POCKET_Z_MM[1], PCB_UNDERSIDE_Z_MM)
# Flat cover on the outside of the floor, held by two plate screws.
CASE_HATCH_COVER_MM = Rect(138.0, 172.0, -237.0, -193.0)
CASE_HATCH_COVER_THICKNESS_MM = 2.0
CASE_HATCH_SCREW_POSITIONS_MM = ((165.2, -234.0), (165.2, -196.0))
CASE_HATCH_SCREW_HOLE_DIAMETER_MM = 3.4

# --- Floor: vents and feet --------------------------------------------------
CASE_VENT_SLOT_MM = (40.0, 3.0)
CASE_VENTS_MM = tuple(
    Rect(96.0, 96.0 + CASE_VENT_SLOT_MM[0], y, y + CASE_VENT_SLOT_MM[1])
    for y in (-230.0, -222.0, -214.0, -206.0, -198.0, -190.0)
)
# Around the edge, under the playing area, and beside the screen, where fingers press.
CASE_FOOT_POSITIONS_MM = (
    *((x, y) for x in (-161.0, 161.0) for y in (-244.0, -40.0, 164.0)),
    *((0.0, y) for y in (-244.0, 164.0)),
    *((x, y) for x in (-40.0, 40.0) for y in (-40.0, 40.0)),
    *((x, -200.0) for x in (-20.0, 20.0)),
)

# --- Rim: finger notches ----------------------------------------------------
# Two cuts in the front rim, reaching under the plate, to lift it.
CASE_FINGER_NOTCHES_MM = tuple(
    Rect(x - 7.5, x + 7.5, CASE_OUTLINE_MM.y0, CASE_OUTLINE_MM.y0 + 5.0)
    for x in (-40.0, 40.0)
)
CASE_FINGER_NOTCH_BOTTOM_Z_MM = 25.0
