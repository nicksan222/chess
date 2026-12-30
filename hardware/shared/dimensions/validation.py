"""Cross-part physical validation and the one-line summary.

Role: checks that the separately defined dimensions fit one another. `validate()` runs on
import of `shared.dimensions`: sizes and print limits, how the board and the plate lie in
the case, that every screw holds and none bottoms out, and at the end the collision model
of `layout_model.py` for all six Pi models. A failure is a real dimension error, so fix
the source values rather than weaken a check. `describe()` gives the summary printed by
the shared and CAD check recipes.
"""

from collections.abc import Iterator, Sequence
from itertools import combinations
from math import hypot, isclose

from shared.components.led_diffuser import LED_DIFFUSER_SIDE_MM
from shared.components.pcb_screw import (
    PCB_SCREW_LENGTH_MM,
    PCB_SCREW_THREAD_DIAMETER_MM,
)
from shared.components.pcb_washer import PCB_WASHER_THICKNESS_MM
from shared.components.plate_screw import (
    PLATE_SCREW_HEAD_HEIGHT_MM,
    PLATE_SCREW_LENGTH_MM,
)
from shared.components.rubber_foot import RUBBER_FOOT_HEIGHT_MM
from shared.components.threaded_insert import INSERT_LENGTH_MM, INSERT_MIN_WALL_MM
from shared.components.touchscreen import TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM

from .board import (
    BOARD_SQUARES,
    COMPACT_BOARD_MAX_HEIGHT_MM,
    COMPACT_BOARD_MAX_SPAN_MM,
    COMPACT_BOARD_MIN_SPAN_MM,
    COMPACT_SQUARE_MAX_MM,
    COMPACT_SQUARE_MIN_MM,
    EXPANDER_BODY_MM,
    EXPANDER_OFFSET_MM,
    EXPANDER_POSITIONS_BY_BANK_MM,
    GRID_COUNT,
    HALL_SENSOR_BODY_MM,
    HALL_SENSOR_HEIGHT_MM,
    HALL_SENSOR_STANDOFF_MM,
    LED_EMITTER_WINDOW_MM,
    LED_PACKAGE_CLEARANCE_PER_SIDE_MM,
    LED_PACKAGE_MAX_SIZE_MM,
    LED_PACKAGE_TOLERANCE_MM,
    LED_POSITION_MM,
    PCB_BOTTOM_EDGE_KEEPOUT_MM,
    PCB_SIZE_MM,
    PCB_THICKNESS_MM,
    PLAYING_SPAN_MM,
    SQUARE_SIZE_MM,
)
from .case import (
    CASE_CENTER_OFFSET_Y_MM,
    CASE_DEPTH_MM,
    CASE_FOOT_POSITIONS_MM,
    CASE_FRAME_WIDTH_MM,
    CASE_HATCH_COVER_THICKNESS_MM,
    CASE_INSERT_HOLE_DEPTH_MM,
    CASE_INSERT_HOLE_DIAMETER_MM,
    CASE_PCB_LEDGE_OVERLAP_MM,
    CASE_RIM_WALL_MM,
    CASE_ROCKER_APERTURE_CENTER_Z_MM,
    CASE_ROCKER_APERTURE_MM,
    CASE_ROCKER_CUTOUT_RANGE_MM,
    CASE_ROCKER_LATCH_MARGIN_MM,
    CASE_ROCKER_PANEL_RANGE_MM,
    CASE_ROCKER_PANEL_THICKNESS_MM,
    CASE_ROCKER_POCKET_Z_MM,
    CASE_WIDTH_MM,
    PCB_MOUNTING_HOLE_DIAMETER_MM,
    PCB_POCKET_CLEARANCE_MM,
    PCB_POCKET_SIZE_MM,
    PCB_SUPPORT_BOSS_DIAMETER_MM,
    PCB_SUPPORT_POSITIONS_MM,
)
from .layout_model import violations
from .printing import (
    FDM_MAX_FIT_CLEARANCE_MM,
    FDM_MIN_FEATURE_MM,
    FDM_MIN_FIT_CLEARANCE_MM,
    FDM_MIN_FLOOR_MM,
    PRINT_SERVICE_TOLERANCE,
    PRINTED_PART_SIZES_MM,
    REFERENCE_SERVICE_BUILD_VOLUME_MM,
    fits_build_volume,
    meets,
    thinnest_service_wall,
)
from .raspberry_pi import PI_MODELS
from .screen import SCREEN_POST_DIAMETER_MM
from .shapes import Point, Shape, gap, outline
from .stack import CASE_FLOOR_MM, CASE_HEIGHT_MM, PCB_TO_PLATE_GAP_MM
from .tile_plate import (
    PIECE_LOCATING_FOOT_HEIGHT_MM,
    PIECE_LOCATING_FOOT_INNER_SIDE_MM,
    PIECE_LOCATING_FOOT_SIDE_MM,
    TILE_PLATE_DARK_SQUARE_DEPTH_MM,
    TILE_PLATE_DIFFUSER_SKIN_MM,
    TILE_PLATE_GAP_PER_SIDE_MM,
    TILE_PLATE_GROOVE_DEPTH_MM,
    TILE_PLATE_GROOVE_WIDTH_MM,
    TILE_PLATE_LED_POCKET_MM,
    TILE_PLATE_LED_WINDOW_MM,
    TILE_PLATE_PI_RELIEF_DEPTH_MM,
    TILE_PLATE_PIECE_SEAT_DEPTH_MM,
    TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM,
    TILE_PLATE_PIECE_SEAT_SIDE_MM,
    TILE_PLATE_SCREEN_OPENING_MM,
    TILE_PLATE_SCREEN_POCKETS_MM,
    TILE_PLATE_SCREW_HEAD_TOP_BELOW_SURFACE_MM,
    TILE_PLATE_SCREW_POSITIONS_MM,
    TILE_PLATE_SCREW_SEAT_MM,
    TILE_PLATE_SIZE_MM,
    TILE_PLATE_THICKNESS_MM,
    TILE_PLATE_THINNEST_SKIN_MM,
)
from .units import MILLIMETRES_PER_INCH

# Space between the LED links, which run through the LED row, and the expander above it.
_EXPANDER_TO_LED_ROW_MM = 1.0
# The board maker's own tolerance on the outline.
_PCB_OUTLINE_TOLERANCE_MM = 0.2
# A steel screw needs about its own diameter of thread in brass.
_M3_ENGAGEMENT_MM = 3.0
# Free depth under a screw tip, for melted plastic and length tolerance.
_UNDER_SCREW_TIP_MM = 1.0


def validate() -> None:
    """Reject dimension sets that are inconsistent or physically implausible."""
    validate_board_format()
    validate_playing_area()
    validate_printable_minimums()
    validate_plate()
    validate_piece_seats()
    validate_board_pocket()
    validate_large_part_gaps()
    validate_screws()
    validate_rocker()
    validate_layout()


def validate_board_format() -> None:
    """An eight-by-eight compact board whose printed parts fit the print service."""
    if GRID_COUNT != 8 or not isclose(PLAYING_SPAN_MM, SQUARE_SIZE_MM * GRID_COUNT):
        raise ValueError("The playing area must be eight squares by eight")
    if not COMPACT_SQUARE_MIN_MM <= SQUARE_SIZE_MM <= COMPACT_SQUARE_MAX_MM:
        raise ValueError("Square size is outside the compact-board design range")
    if any(
        not COMPACT_BOARD_MIN_SPAN_MM <= span <= COMPACT_BOARD_MAX_SPAN_MM
        for span in PCB_SIZE_MM[:2]
    ):
        raise ValueError("The circuit board is outside the compact product range")
    if CASE_HEIGHT_MM > COMPACT_BOARD_MAX_HEIGHT_MM:
        raise ValueError("Finished board is too tall for the compact product range")
    for part_size in PRINTED_PART_SIZES_MM:
        if not fits_build_volume(part_size, REFERENCE_SERVICE_BUILD_VOLUME_MM):
            raise ValueError(f"A printed part of {part_size} mm exceeds the service")


def validate_playing_area() -> None:
    """Each square keeps its own LED and sensor; the expanders stay off the LED links."""
    BOARD_SQUARES.validate_topology()
    half = SQUARE_SIZE_MM / 2.0
    if any(
        half - abs(position) - pocket / 2.0 < FDM_MIN_FEATURE_MM
        for position, pocket in zip(
            LED_POSITION_MM, TILE_PLATE_LED_POCKET_MM[:2], strict=True
        )
    ):
        raise ValueError("LED pocket crosses into the neighbouring square")
    if max(HALL_SENSOR_BODY_MM) > SQUARE_SIZE_MM - 2.0 * FDM_MIN_FEATURE_MM:
        raise ValueError("Hall sensor body does not fit within one square")
    tallest = max(
        HALL_SENSOR_HEIGHT_MM + HALL_SENSOR_STANDOFF_MM,
        LED_PACKAGE_MAX_SIZE_MM[2],
        EXPANDER_BODY_MM[2],
    )
    if tallest > PCB_TO_PLATE_GAP_MM:
        raise ValueError("Plate would foul a component in the playing area")
    if len(set(EXPANDER_POSITIONS_BY_BANK_MM.values())) != 8:
        raise ValueError("Eight GPIO expanders need eight positions")
    # The middle of a bank is a grid line, so the nearest LEDs are those of the row below.
    led_row_top = LED_POSITION_MM[1] - half + LED_PACKAGE_MAX_SIZE_MM[1] / 2.0
    expander_bottom = EXPANDER_OFFSET_MM[1] - EXPANDER_BODY_MM[1] / 2.0
    if not meets(expander_bottom - led_row_top, _EXPANDER_TO_LED_ROW_MM):
        raise ValueError("A GPIO expander stands in the row of LED links")


def validate_printable_minimums() -> None:
    """No wall, floor or web is thinner than the printer can make."""
    minimums = {
        "case floor": (CASE_FLOOR_MM, FDM_MIN_FLOOR_MM),
        "case rim": (CASE_RIM_WALL_MM, FDM_MIN_FEATURE_MM),
        "case frame": (CASE_FRAME_WIDTH_MM, FDM_MIN_FEATURE_MM),
        "plate thickness": (TILE_PLATE_THICKNESS_MM, FDM_MIN_FEATURE_MM),
        "plate groove": (TILE_PLATE_GROOVE_WIDTH_MM, FDM_MIN_FEATURE_MM),
        "plate over the Pi": (
            TILE_PLATE_THICKNESS_MM - TILE_PLATE_PI_RELIEF_DEPTH_MM,
            FDM_MIN_FLOOR_MM,
        ),
        "support boss wall": (
            (PCB_SUPPORT_BOSS_DIAMETER_MM - CASE_INSERT_HOLE_DIAMETER_MM) / 2.0,
            INSERT_MIN_WALL_MM,
        ),
        "screen post wall": (
            (SCREEN_POST_DIAMETER_MM - CASE_INSERT_HOLE_DIAMETER_MM) / 2.0,
            INSERT_MIN_WALL_MM,
        ),
        "hatch cover": (CASE_HATCH_COVER_THICKNESS_MM, FDM_MIN_FLOOR_MM),
    }
    for name, (dimension, minimum) in minimums.items():
        if not meets(dimension, minimum):
            raise ValueError(f"{name} is below the printable minimum")
    for name, dimension, longest_side in _plate_walls_at_the_screen():
        if not meets(dimension, thinnest_service_wall(longest_side)):
            raise ValueError(f"{name} is below the printable minimum")


def _plate_walls_at_the_screen() -> Iterator[tuple[str, float, float]]:
    """Name, thickness and longest side of the roofs and ribs around the screen pockets."""

    def longest_side(shape: Shape) -> float:
        return max(outline(shape).size_mm)

    for pocket, depth in TILE_PLATE_SCREEN_POCKETS_MM:
        yield (
            "plate over the ends of the screen",
            TILE_PLATE_THICKNESS_MM - depth,
            longest_side(pocket),
        )
    hollows = (
        *(pocket for pocket, _ in TILE_PLATE_SCREEN_POCKETS_MM),
        TILE_PLATE_SCREEN_OPENING_MM,
    )
    for a, b in combinations(hollows, 2):
        # Hollows that share some space are one. A rib is no longer than the shorter hollow.
        if (rib := gap(a, b)) >= 0.0:
            yield (
                "plate between two hollows at the screen",
                rib,
                min(longest_side(a), longest_side(b)),
            )


def validate_plate() -> None:
    """LED pockets, windows, film and grooves leave a closed, printable plate."""
    for pocket, window, package, emitter in zip(
        TILE_PLATE_LED_POCKET_MM[:2],
        TILE_PLATE_LED_WINDOW_MM,
        LED_PACKAGE_MAX_SIZE_MM[:2],
        LED_EMITTER_WINDOW_MM,
        strict=True,
    ):
        if pocket < package + 2.0 * LED_PACKAGE_CLEARANCE_PER_SIDE_MM:
            raise ValueError("LED pocket does not clear the largest LED package")
        if window < emitter + LED_PACKAGE_TOLERANCE_MM:
            raise ValueError("LED window must expose the whole emitter")
        if not meets((pocket - window) / 2.0, FDM_MIN_FEATURE_MM):
            raise ValueError("LED window must retain a printable surrounding roof")
        if not window < LED_DIFFUSER_SIDE_MM <= pocket:
            raise ValueError("Diffuser film must cover the window inside its pocket")
    under_dark_square = TILE_PLATE_DIFFUSER_SKIN_MM - TILE_PLATE_DARK_SQUARE_DEPTH_MM
    under_groove = TILE_PLATE_THICKNESS_MM - TILE_PLATE_GROOVE_DEPTH_MM
    if not meets(min(under_dark_square, under_groove), TILE_PLATE_THINNEST_SKIN_MM):
        raise ValueError("The plate is too thin under a dark square or a groove")


def validate_piece_seats() -> None:
    """Pieces drop into their ring channels, which leave a solid floor on the sensor."""
    if not 0 < PIECE_LOCATING_FOOT_HEIGHT_MM < TILE_PLATE_PIECE_SEAT_DEPTH_MM:
        raise ValueError(
            "Piece locating foot must fit inside its seat without bottoming out"
        )
    if not 0 < TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM < TILE_PLATE_PIECE_SEAT_SIDE_MM:
        raise ValueError("Piece ring channel must retain a positive center island")
    channel = (TILE_PLATE_PIECE_SEAT_SIDE_MM - TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM) / 2
    foot = (PIECE_LOCATING_FOOT_SIDE_MM - PIECE_LOCATING_FOOT_INNER_SIDE_MM) / 2
    if not meets(min(channel, foot), FDM_MIN_FEATURE_MM):
        raise ValueError("Piece ring channel and ring foot need printable widths")
    inside = (
        PIECE_LOCATING_FOOT_INNER_SIDE_MM - TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM
    ) / 2
    if not FDM_MIN_FIT_CLEARANCE_MM <= inside <= FDM_MAX_FIT_CLEARANCE_MM:
        raise ValueError("Piece ring foot must clear its center island")
    outside = (TILE_PLATE_PIECE_SEAT_SIDE_MM - PIECE_LOCATING_FOOT_SIDE_MM) / 2
    if not FDM_MIN_FIT_CLEARANCE_MM <= outside <= FDM_MAX_FIT_CLEARANCE_MM:
        raise ValueError("Piece locating foot needs printable side clearance")
    floor = (
        TILE_PLATE_THICKNESS_MM
        - TILE_PLATE_DARK_SQUARE_DEPTH_MM
        - TILE_PLATE_PIECE_SEAT_DEPTH_MM
    )
    if not meets(floor, TILE_PLATE_THINNEST_SKIN_MM):
        raise ValueError("Piece seat would break its solid floor above the sensor")
    half_seat = TILE_PLATE_PIECE_SEAT_SIDE_MM / 2.0
    to_led_pocket = max(
        abs(position) - pocket / 2.0 - half_seat
        for position, pocket in zip(
            LED_POSITION_MM, TILE_PLATE_LED_POCKET_MM[:2], strict=True
        )
    )
    if not meets(to_led_pocket, FDM_MIN_FEATURE_MM):
        raise ValueError("Piece seat overlaps the LED pocket")


def validate_board_pocket() -> None:
    """The board rests on a ledge on all four sides, wherever it lies in its pocket."""
    bearing = CASE_PCB_LEDGE_OVERLAP_MM - PCB_POCKET_CLEARANCE_MM
    if not meets(bearing, FDM_MIN_FEATURE_MM):
        raise ValueError("The PCB ledge does not support every board edge")
    if not meets(
        PCB_BOTTOM_EDGE_KEEPOUT_MM, CASE_PCB_LEDGE_OVERLAP_MM + PCB_POCKET_CLEARANCE_MM
    ):
        raise ValueError("The PCB ledge reaches past the bottom-side edge keepout")


def validate_large_part_gaps() -> None:
    """Long prints vary by more than a fit clearance, so their gaps follow the service."""
    board_side, plate_side = max(PCB_POCKET_SIZE_MM), max(TILE_PLATE_SIZE_MM)
    pocket_error = (
        PRINT_SERVICE_TOLERANCE * board_side + _PCB_OUTLINE_TOLERANCE_MM
    ) / 2
    if not meets(PCB_POCKET_CLEARANCE_MM, pocket_error):
        raise ValueError("A pocket printed too small would not take the board")
    # Plate too large and case too small, each by the full tolerance.
    if not meets(TILE_PLATE_GAP_PER_SIDE_MM, PRINT_SERVICE_TOLERANCE * plate_side):
        raise ValueError("A plate printed too large would not enter the case")
    farthest_boss = max(
        hypot(x, y - CASE_CENTER_OFFSET_Y_MM) for x, y in PCB_SUPPORT_POSITIONS_MM
    )
    hole_play = (PCB_MOUNTING_HOLE_DIAMETER_MM - PCB_SCREW_THREAD_DIAMETER_MM) / 2.0
    if not meets(hole_play, PRINT_SERVICE_TOLERANCE * farthest_boss):
        raise ValueError("A boss could stand outside the play of its board hole")


def validate_screws() -> None:
    """Every screw catches enough thread, none bottoms out and no head is in the way."""
    engaged = {
        "board": PCB_SCREW_LENGTH_MM - PCB_WASHER_THICKNESS_MM - PCB_THICKNESS_MM,
        "plate": PLATE_SCREW_LENGTH_MM - TILE_PLATE_SCREW_SEAT_MM,
        "hatch": PLATE_SCREW_LENGTH_MM - CASE_HATCH_COVER_THICKNESS_MM,
        # Through the circuit board of the screen, which lies on the insert.
        "screen": PLATE_SCREW_LENGTH_MM + TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM,
    }
    if INSERT_LENGTH_MM > CASE_INSERT_HOLE_DEPTH_MM:
        raise ValueError("A threaded insert does not fit its hole")
    for name, depth in engaged.items():
        if min(depth, INSERT_LENGTH_MM) < _M3_ENGAGEMENT_MM:
            raise ValueError(f"The {name} screw catches too little thread")
        if not meets(CASE_INSERT_HOLE_DEPTH_MM - depth, _UNDER_SCREW_TIP_MM):
            raise ValueError(f"The {name} screw bottoms out in its hole")
    if TILE_PLATE_SCREW_HEAD_TOP_BELOW_SURFACE_MM < 0.0:
        raise ValueError("A plate screw head stands proud of the plate")
    if not meets(TILE_PLATE_SCREW_SEAT_MM, FDM_MIN_FLOOR_MM):
        raise ValueError("The plate is too thin under a screw head")
    if (
        CASE_HATCH_COVER_THICKNESS_MM + PLATE_SCREW_HEAD_HEIGHT_MM
        >= RUBBER_FOOT_HEIGHT_MM
    ):
        raise ValueError("The hatch cover stands lower than the feet")
    groups: tuple[tuple[str, Sequence[Point], int], ...] = (
        ("board screws", PCB_SUPPORT_POSITIONS_MM, 20),
        ("plate screws", TILE_PLATE_SCREW_POSITIONS_MM, 12),
        ("feet", CASE_FOOT_POSITIONS_MM, 14),
    )
    for name, positions, count in groups:
        if len(positions) != count or len(set(positions)) != count:
            raise ValueError(f"The case needs {count} {name} at different places")


def validate_rocker() -> None:
    """The snap-in rocker fits its cutout in a wall pocketed to panel thickness."""
    if not all(
        smallest <= side <= largest
        for side, (smallest, largest) in zip(
            CASE_ROCKER_APERTURE_MM, CASE_ROCKER_CUTOUT_RANGE_MM, strict=True
        )
    ):
        raise ValueError("Rocker aperture is not the cutout that every maker accepts")
    low, high = CASE_ROCKER_PANEL_RANGE_MM
    if not low <= CASE_ROCKER_PANEL_THICKNESS_MM <= high:
        raise ValueError("Rocker panel is outside the cutout's panel-thickness row")
    half_height = CASE_ROCKER_APERTURE_MM[1] / 2.0
    bottom, top = CASE_ROCKER_POCKET_Z_MM
    latch_room = min(
        CASE_ROCKER_APERTURE_CENTER_Z_MM - half_height - bottom,
        top - CASE_ROCKER_APERTURE_CENTER_Z_MM - half_height,
    )
    if not meets(latch_room, CASE_ROCKER_LATCH_MARGIN_MM) or bottom < CASE_FLOOR_MM:
        raise ValueError("Rocker wall pocket leaves no room for the snap-in latches")


def validate_layout() -> None:
    """Nothing collides, whichever of the six Pi models is fitted."""
    for model in PI_MODELS:
        failed = violations(model)
        if failed:
            raise ValueError(f"With {model.name}: {'; '.join(failed)}")


def describe(domain: str = "Shared hardware") -> str:
    """Return a compact summary suitable for domain validation commands."""
    return (
        f"{domain} dimensions valid: "
        f"{GRID_COUNT} x {SQUARE_SIZE_MM:g} mm = {PLAYING_SPAN_MM:g} mm playing span; "
        f"case {CASE_WIDTH_MM:g} x {CASE_DEPTH_MM:g} x {CASE_HEIGHT_MM:g} mm "
        f"({CASE_DEPTH_MM / MILLIMETRES_PER_INCH:.1f} in deep); "
        f"plate {TILE_PLATE_SIZE_MM[0]:g} x {TILE_PLATE_SIZE_MM[1]:g} mm; "
        f"board {PCB_SIZE_MM[0]:g} x {PCB_SIZE_MM[1]:g} mm; "
        f"{len(PI_MODELS)} Raspberry Pi models"
    )
