"""Heights of the stacked parts, measured from the outside of the case floor.

Role: the one vertical ruler. Floor, cavity, circuit board, air gap and plate add up to
the case height, and every other module takes its Z values from here. The case height is
fixed; the cavity under the board is what is left.
"""

from .board import PCB_THICKNESS_MM

CASE_HEIGHT_MM = 30.0
CASE_FLOOR_MM = 3.0
TILE_PLATE_THICKNESS_MM = 3.0
# Room for the LEDs and for the screw heads that carry the middle of the plate.
PCB_TO_PLATE_GAP_MM = 4.0

TILE_PLATE_UNDERSIDE_Z_MM = CASE_HEIGHT_MM - TILE_PLATE_THICKNESS_MM
PCB_TOP_Z_MM = TILE_PLATE_UNDERSIDE_Z_MM - PCB_TO_PLATE_GAP_MM
PCB_UNDERSIDE_Z_MM = PCB_TOP_Z_MM - PCB_THICKNESS_MM
CASE_CAVITY_HEIGHT_MM = PCB_UNDERSIDE_Z_MM - CASE_FLOOR_MM
