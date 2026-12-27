"""The board's physical shape: size, openings, holes and copper-free areas."""

from __future__ import annotations

from itertools import product
from typing import TYPE_CHECKING

from pcb.board.markings import IDENTITY, grid_lines, labels
from pcb.board.placement import board_point
from pcb.board.planes import board_planes
from pcb.board.stackup import COPPER_LAYERS, SIGNALS, STACKUP
from pcb.harness import BoardOutline, Cutout, Side
from pcb.harness.base.pcbnew.layout import (
    BoardLayout,
    Fiducial,
    Keepout,
    MountingHole,
)
from shared import dimensions
from shared.components.pi_spacer import PI_SPACER_OUTER_DIAMETER_MM

if TYPE_CHECKING:
    from pcb.board.board import Board
    from pcb.board.nets import BoardNet
    from shared.dimensions.shapes import Rect

# Free space between the metal spacers of the Pi and any copper on either face.
SPACER_CLEARANCE_MM = 0.3


def _on_board(area: Rect) -> tuple[float, float, float, float]:
    """Left, bottom, right and top of an area of the shared contract."""
    corner, opposite = board_point(area.x0, area.y0), board_point(area.x1, area.y1)
    return corner.x_mm, corner.y_mm, opposite.x_mm, opposite.y_mm


# --- Outline -----------------------------------------------------------------


def _opening(area: Rect) -> Cutout:
    width_mm, height_mm = area.size_mm
    return Cutout(
        board_point(*area.centre_mm),
        width_mm,
        height_mm,
        dimensions.PCB_OPENING_CORNER_RADIUS_MM,
    )


OUTLINE = BoardOutline(
    dimensions.PCB_SIZE_MM[0],
    dimensions.PCB_SIZE_MM[1],
    (
        _opening(dimensions.PCB_SCREEN_OPENING_MM),
        _opening(dimensions.PCB_PI_OPENING_MM),
    ),
)

# --- Holes and areas without copper ------------------------------------------


def screw_holes() -> tuple[MountingHole, ...]:
    """The board screws. Their steel washers can sit off centre, so copper keeps away."""
    return tuple(
        MountingHole(
            f"H{number}",
            board_point(*position),
            dimensions.PCB_MOUNTING_HOLE_DIAMETER_MM,
            keepout_diameter_mm=2 * dimensions.PCB_SCREW_COPPER_KEEPOUT_RADIUS_MM,
        )
        for number, position in enumerate(dimensions.PCB_SUPPORT_POSITIONS_MM, 1)
    )


def spacer_holes() -> tuple[MountingHole, ...]:
    """For the spacers of the Pi: six holes, of which each model uses four.

    The spacers are metal, and so are the screws that hold them from above.
    """
    first = len(dimensions.PCB_SUPPORT_POSITIONS_MM) + 1
    return tuple(
        MountingHole(
            f"H{number}",
            board_point(*position),
            dimensions.PI_SPACER_HOLE_DIAMETER_MM,
            keepout_diameter_mm=PI_SPACER_OUTER_DIAMETER_MM + 2 * SPACER_CLEARANCE_MM,
            keepout_layers=SIGNALS,
        )
        for number, position in enumerate(dimensions.PI_SPACER_POSITIONS_MM, first)
    )


def antenna_areas() -> tuple[Keepout, ...]:
    """Copper on any layer near the antenna of a Pi would weaken its radio."""
    return tuple(
        Keepout(f"Antenna {number}", _on_board(area))
        for number, area in enumerate(dimensions.ANTENNA_KEEPOUTS_MM, 1)
    )


def alignment_marks() -> tuple[Fiducial, ...]:
    """The same three marks on both sides, for a line that assembles either side."""
    return tuple(
        Fiducial(
            f"FID{number}",
            board_point(*position),
            side,
            dimensions.FIDUCIAL_DIAMETER_MM,
            dimensions.FIDUCIAL_MASK_OPENING_MM,
        )
        for number, (side, position) in enumerate(
            product(Side, dimensions.FIDUCIAL_POSITIONS_MM), start=1
        )
    )


def board_layout(board: Board) -> BoardLayout[BoardNet]:
    """Describe the finished board; its limits follow the finest placed package."""
    minimum_clearance_mm, minimum_track_width_mm = board.design_rules.minimums(board)
    return BoardLayout(
        copper_layers=COPPER_LAYERS,
        thickness_mm=dimensions.PCB_THICKNESS_MM,
        edge_clearance_mm=board.design_rules.routing.edge_clearance_mm,
        minimum_clearance_mm=minimum_clearance_mm,
        minimum_track_width_mm=minimum_track_width_mm,
        planes=board_planes(),
        holes=(*screw_holes(), *spacer_holes()),
        labels=labels(),
        lines=grid_lines(),
        keepouts=antenna_areas(),
        fiducials=alignment_marks(),
        stackup=STACKUP,
        identity=IDENTITY,
    )
