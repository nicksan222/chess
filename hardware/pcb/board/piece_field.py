"""The field that the magnets under the pieces put through the Hall sensors.

A disc that is magnetised along its axis has the field of a current around its rim, which
Biot and Savart's law gives at any point. The rest of this module says how strong a magnet
can be, and how near to a sensor or how far from it a seated piece can hold it.

The model does not know:

- Steel. The nearest screw stands 24 mm beside a sensor.
- Pieces that stand beside their groove or lean, and pieces in a moving hand.
- Magnets that heat has weakened for good.
- A board that bends between its screws.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from heapq import nlargest
from math import cos, hypot, sqrt, tau

from pcb.board.board import Board
from pcb.board.placement import board_point
from shared import dimensions as d
from shared.components import PIECE_MAGNET
from shared.components.pcb_screw import (
    PCB_SCREW_HEAD_HEIGHT_MM,
    PCB_SCREW_THREAD_DIAMETER_MM,
)
from shared.components.pcb_washer import PCB_WASHER_THICKNESS_MM
from shared.components.piece_magnet import (
    PIECE_MAGNET_OFF_CENTRE_MAX_MM,
    PIECE_MAGNET_RECESS_MAX_MM,
    PIECE_MAGNET_REMANENCE_TESLA,
    PIECE_MAGNET_TOLERANCE_MM,
)
from shared.kit import OFF_BOARD_QUANTITIES
from shared.squares import BoardSquare

# --- The magnet ---------------------------------------------------------------

# The share of its remanence that neodymium loses per kelvin, the same for N35 to N52
# (Arnold Magnetic Technologies, catalogue 151021, measured from 20 to 60 °C).
REMANENCE_LOSS_PER_KELVIN = 0.0012
REMANENCE_STATED_AT_CELSIUS = 20.0
# The warmest that the bench check `heat` allows the board to get.
WARMEST_CELSIUS = 60.0
# Assumed: an unheated room.
COLDEST_CELSIUS = 10.0

# Enough points on the rim to give the field to one part in ten thousand.
_RIM_POINTS = 12
_RIM_COSINES = tuple(
    cos((step + 0.5) * tau / _RIM_POINTS) for step in range(_RIM_POINTS)
)


@dataclass(frozen=True)
class DiscMagnet:
    """One disc, magnetised along its axis."""

    diameter_mm: float
    thickness_mm: float
    remanence_tesla: float

    def field_millitesla(self, beside_mm: float, below_mm: float) -> float:
        """The vertical field at a point below the lower face and beside the axis.

        Farther out than about 1.4 times the depth the field returns, and is negative.
        """
        radius = self.diameter_mm / 2
        top_mm = below_mm + self.thickness_mm
        around = 0.0
        for cosine in _RIM_COSINES:
            along = beside_mm * cosine
            # Square of the distance to this point of the rim, seen from above.
            apart = radius**2 + beside_mm**2 - 2 * radius * along
            # The current flows on every height of the rim, from the lower face to the top.
            to_top = top_mm / sqrt(apart + top_mm**2)
            to_bottom = below_mm / sqrt(apart + below_mm**2)
            around += radius * (radius - along) / apart * (to_top - to_bottom)
        return 1000 * self.remanence_tesla / 2 * around / _RIM_POINTS


@dataclass(frozen=True)
class MagnetType:
    """What a shop may deliver under one name."""

    diameter_mm: float
    thickness_mm: float
    # Smallest and largest at 20 °C.
    remanence_tesla: tuple[float, float]

    @classmethod
    def approved(cls) -> MagnetType:
        diameter, _, thickness = PIECE_MAGNET.require_body_mm()
        return cls(diameter, thickness, PIECE_MAGNET_REMANENCE_TESLA)

    def weakest(self, celsius: float) -> DiscMagnet:
        """The smallest disc of the weakest material."""
        return self._at_limit(
            -PIECE_MAGNET_TOLERANCE_MM, self.remanence_tesla[0], celsius
        )

    def strongest(self, celsius: float) -> DiscMagnet:
        """The largest disc of the strongest material."""
        return self._at_limit(
            PIECE_MAGNET_TOLERANCE_MM, self.remanence_tesla[1], celsius
        )

    def _at_limit(self, larger_mm: float, tesla: float, celsius: float) -> DiscMagnet:
        warmer = celsius - REMANENCE_STATED_AT_CELSIUS
        return DiscMagnet(
            self.diameter_mm + larger_mm,
            self.thickness_mm + larger_mm,
            tesla * (1 - REMANENCE_LOSS_PER_KELVIN * warmer),
        )


# --- Where the pieces hold it ---------------------------------------------------

# TI SLVSDC7H, figure 7-8, SOT-23: the Hall element above the board, and how far it may
# lie off the middle of the package.
ELEMENT_ABOVE_BOARD_MM = (0.57, 0.73)
ELEMENT_OFF_CENTRE_MM = 0.07
# pcbway.com/capabilities.html, read on 2026-12-29, row 28, for boards of 1.6 mm with several
# layers. The table of stacks says 10 %, which is less.
BOARD_THICKNESS_TOLERANCE_MM = 0.18
# The most that the bench check `printed-fit` accepts.
PLATE_OUT_OF_FLAT_MM = 1.0
# Assumed. The bench check `printed-samples` accepts no more.
PLATE_THICKNESS_TOLERANCE_MM = 0.2


@dataclass(frozen=True)
class SeatedPieces:
    """Where the magnets of pieces in their grooves can lie above the Hall elements."""

    # From an element up to the lower face of the magnet, on a light square.
    lowest_mm: float
    highest_mm: float
    dark_square_depth_mm: float
    # How far a piece alone, and the whole plate, can shift along X and along Y.
    piece_play_mm: float
    plate_play_mm: float
    # How much too large or too small the plate can be, as a fraction of a length.
    plate_scale_error: float

    @classmethod
    def approved(cls) -> SeatedPieces:
        """The heights and gaps of the shared contract at their limits."""
        element_low, element_high = ELEMENT_ABOVE_BOARD_MM
        # A sagging plate comes to lie on the heads of the board screws.
        sagging = PCB_WASHER_THICKNESS_MM + PCB_SCREW_HEAD_HEIGHT_MM
        bulging = (
            d.PCB_TO_PLATE_GAP_MM
            + BOARD_THICKNESS_TOLERANCE_MM
            + d.CASE_HEIGHT_MM * d.PRINT_SERVICE_TOLERANCE
            + PLATE_OUT_OF_FLAT_MM
        )
        thinnest = d.TILE_PLATE_THICKNESS_MM - PLATE_THICKNESS_TOLERANCE_MM
        thickest = d.TILE_PLATE_THICKNESS_MM + PLATE_THICKNESS_TOLERANCE_MM
        in_groove = (
            d.TILE_PLATE_PIECE_SEAT_SIDE_MM - d.PIECE_LOCATING_FOOT_SIDE_MM
        ) / 2
        board_on_screws = (
            d.PCB_MOUNTING_HOLE_DIAMETER_MM - PCB_SCREW_THREAD_DIAMETER_MM
        ) / 2
        # The plate has M3 screws as well, in slots.
        plate_on_screws = (
            d.TILE_PLATE_SCREW_SLOT_MM[0] - PCB_SCREW_THREAD_DIAMETER_MM
        ) / 2
        return cls(
            lowest_mm=sagging + thinnest - element_high,
            highest_mm=bulging + thickest + PIECE_MAGNET_RECESS_MAX_MM - element_low,
            dark_square_depth_mm=d.TILE_PLATE_DARK_SQUARE_DEPTH_MM,
            piece_play_mm=in_groove + PIECE_MAGNET_OFF_CENTRE_MAX_MM,
            plate_play_mm=board_on_screws + plate_on_screws + ELEMENT_OFF_CENTRE_MM,
            plate_scale_error=d.PRINT_SERVICE_TOLERANCE,
        )


# --- The field at every sensor ----------------------------------------------------

# The most anywhere on Earth: 65 000 nT (NOAA, geomagnetism frequently asked questions).
EARTH_FIELD_MILLITESLA = 0.065
OTHER_PIECES = OFF_BOARD_QUANTITIES[PIECE_MAGNET.key] - 1


def occupied_square_fields(
    board: Board, magnet: MagnetType, seated: SeatedPieces
) -> dict[str, float]:
    """The weakest field at the sensor under a piece, in millitesla by square.

    The piece holds a weak magnet high and off centre, the board is warm, and the crowd
    around it and the Earth push the other way.
    """
    own, others = magnet.weakest(WARMEST_CELSIUS), magnet.strongest(WARMEST_CELSIUS)
    return {
        square.name: own.field_millitesla(
            _farthest_mm(board, square, seated), seated.highest_mm
        )
        - _crowd_field(board, others, seated, square)
        - EARTH_FIELD_MILLITESLA
        for square in d.BOARD_SQUARES
    }


def empty_square_fields(
    board: Board, magnet: MagnetType, seated: SeatedPieces
) -> dict[str, float]:
    """The strongest field left at the sensor of an empty square, in millitesla by square.

    The magnets are strong and cold, and the Earth pushes the same way as the crowd.
    """
    others = magnet.strongest(COLDEST_CELSIUS)
    return {
        square.name: _crowd_field(board, others, seated, square)
        + EARTH_FIELD_MILLITESLA
        for square in d.BOARD_SQUARES
    }


def _farthest_mm(board: Board, square: BoardSquare, seated: SeatedPieces) -> float:
    """How far beside the sensor of its square the magnet of a piece can be."""
    play = seated.piece_play_mm + seated.plate_play_mm

    def beside_mm(scale: float) -> float:
        right, up = _from_sensor(board, square, square, scale)
        return hypot(abs(right) + play, abs(up) + play)

    return max(
        beside_mm(1 - seated.plate_scale_error), beside_mm(1 + seated.plate_scale_error)
    )


def _crowd_field(
    board: Board, magnet: DiscMagnet, seated: SeatedPieces, square: BoardSquare
) -> float:
    """What all other pieces of a set do to one sensor when they crowd around it.

    Their magnets have the same pole down, so that the fields add up. Any other choice of
    poles gives less.
    """
    play = seated.plate_play_mm
    return max(
        sum(
            nlargest(
                OTHER_PIECES,
                _neighbour_fields(board, magnet, seated, square, (right, up)),
            )
        )
        for right in (-play, play)
        for up in (-play, play)
    )


def _neighbour_fields(
    board: Board,
    magnet: DiscMagnet,
    seated: SeatedPieces,
    sensed: BoardSquare,
    plate_shift_mm: tuple[float, float],
) -> Iterator[float]:
    """The strength at one sensor of a piece on every other square."""
    for square in d.BOARD_SQUARES:
        if square == sensed:
            continue
        middle = _from_sensor(board, sensed, square, 1 - seated.plate_scale_error)
        right, up = (
            max(abs(along + shift) - seated.piece_play_mm, 0.0)
            for along, shift in zip(middle, plate_shift_mm, strict=True)
        )
        depth = seated.dark_square_depth_mm if square.is_dark else 0.0
        yield abs(magnet.field_millitesla(hypot(right, up), seated.lowest_mm - depth))


def _from_sensor(
    board: Board, sensed: BoardSquare, square: BoardSquare, scale: float
) -> tuple[float, float]:
    """The way from a square's sensor to the middle of a square on a scaled plate."""
    sensor = board.sensors[sensed.name].placement
    x_mm, y_mm = square.centre_mm
    middle = board_point(x_mm * scale, y_mm * scale)
    return middle.x_mm - sensor.x_mm, middle.y_mm - sensor.y_mm
