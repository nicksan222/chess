"""Where the plate starts and ends, and how far a cutter reaches past its faces."""

from shared import dimensions as d
from shared.dimensions.shapes import Span

UNDERSIDE_Z_MM = d.TILE_PLATE_UNDERSIDE_Z_MM
TOP_Z_MM = d.CASE_HEIGHT_MM
# The one filament change: dark below, light above. Dark squares are cut down to it.
COLOUR_CHANGE_Z_MM = TOP_Z_MM - d.TILE_PLATE_LIGHT_SKIN_MM
# Printed lying on its underside, so this is the layer height to tell the print service.
COLOUR_CHANGE_ABOVE_BED_MM = COLOUR_CHANGE_Z_MM - UNDERSIDE_Z_MM

THROUGH_MM: Span = (
    UNDERSIDE_Z_MM - d.BOOLEAN_THROUGH_OVERLAP_MM,
    TOP_Z_MM + d.BOOLEAN_THROUGH_OVERLAP_MM,
)


def from_above(floor_z: float) -> Span:
    """Height range of a cutter that opens the top face down to `floor_z`."""
    return (floor_z, TOP_Z_MM + d.BOOLEAN_RECESS_OVERLAP_MM)


def from_below(depth: float) -> Span:
    """Height range of a cutter that opens the underside `depth` deep."""
    return (UNDERSIDE_Z_MM - d.BOOLEAN_RECESS_OVERLAP_MM, UNDERSIDE_Z_MM + depth)
