"""FDM guardrails and build-volume checks for printed parts."""

from math import isclose

from .case import (
    CASE_HATCH_COVER_MM,
    CASE_HATCH_COVER_THICKNESS_MM,
    CASE_OUTER_SIZE_MM,
)
from .tile_plate import TILE_PLATE_SIZE_MM

# Prototype FDM guardrails. These catch implausible geometry, but do not replace
# printer-, material-, and orientation-specific slicer validation.
#
# Case and plate are larger than a desktop printer bed, so they come from an FDM print
# service. The desktop figure documents that fact and gates nothing.
REFERENCE_DESKTOP_BUILD_VOLUME_MM = (256.0, 256.0, 256.0)
REFERENCE_SERVICE_BUILD_VOLUME_MM = (600.0, 500.0, 500.0)
# Size error of the assumed service, as a fraction of a length. A service of 0.4 % needs
# wider gaps around the board and the plate, and larger board holes.
PRINT_SERVICE_TOLERANCE = 0.002
PRINT_BED_EDGE_MARGIN_MM = 5.0
FDM_REFERENCE_NOZZLE_MM = 0.4
FDM_MIN_FEATURE_MM = 2.0 * FDM_REFERENCE_NOZZLE_MM
FDM_MIN_FLOOR_MM = 1.0
# The longest side of a small face, and the wall it needs: the FDM row of PCBWay's table
# (help centre, "Wall thickness issue", 2026-12-30). SLS, MJF and resin may be thinner.
_PRINT_SERVICE_WALLS_MM = ((10.0, 1.2), (50.0, 1.5))
# Gap per side between small parts that locate each other. The case, board and plate are
# too long for it: their gaps follow from `PRINT_SERVICE_TOLERANCE`.
FDM_MIN_FIT_CLEARANCE_MM = 0.2
FDM_MAX_FIT_CLEARANCE_MM = 0.5

# Boolean robustness. Cutters overhang the surface they break so coplanar faces
# never meet, which is what keeps the exact solver from leaving holes.
BOOLEAN_RECESS_OVERLAP_MM = 0.2
BOOLEAN_THROUGH_OVERLAP_MM = 0.4

# Case, plate and hatch cover, each printed in one piece.
PRINTED_PART_SIZES_MM = (
    CASE_OUTER_SIZE_MM,
    TILE_PLATE_SIZE_MM,
    (*CASE_HATCH_COVER_MM.size_mm, CASE_HATCH_COVER_THICKNESS_MM),
)


def meets(value: float, minimum: float) -> bool:
    """Floating-point safe "value is at least minimum".

    Derived dimensions are sums and differences of decimals, so an exact
    comparison rejects geometry that is on the limit by one part in 10^16.
    """
    return value > minimum or isclose(value, minimum, abs_tol=1e-9)


def thinnest_service_wall(longest_side_mm: float) -> float:
    """The thinnest wall that the print service takes over a small hollow."""
    for side, wall in _PRINT_SERVICE_WALLS_MM:
        if longest_side_mm <= side:
            return wall
    raise ValueError(f"a face {longest_side_mm:g} mm long is no small hollow")


def usable_build_volume(
    build_volume_mm: tuple[float, float, float],
) -> tuple[float, float, float]:
    """Return the build volume after reserving an edge margin on every side."""
    return (
        build_volume_mm[0] - 2.0 * PRINT_BED_EDGE_MARGIN_MM,
        build_volume_mm[1] - 2.0 * PRINT_BED_EDGE_MARGIN_MM,
        build_volume_mm[2] - 2.0 * PRINT_BED_EDGE_MARGIN_MM,
    )


def fits_build_volume(
    part_dimensions_mm: tuple[float, float, float],
    build_volume_mm: tuple[float, float, float],
) -> bool:
    """Check whether an axis-aligned part fits after rotation and bed margins."""
    part = sorted(part_dimensions_mm)
    usable = sorted(usable_build_volume(build_volume_mm))
    return all(
        part_axis <= bed_axis for part_axis, bed_axis in zip(part, usable, strict=True)
    )
