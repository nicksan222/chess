"""The board's physical shape: size, layers, planes, holes and copper limits."""

from __future__ import annotations

from itertools import product
from typing import TYPE_CHECKING

from pcb.board.markings import grid_lines, labels
from pcb.board.placement import board_point
from pcb.board.stackup import COPPER_LAYERS, PLANES
from pcb.harness import BoardOutline, Net, Point, Side, Via
from pcb.harness.base.pcbnew.design_rules import DesignRules
from pcb.harness.base.pcbnew.layout import (
    BoardLayout,
    Fiducial,
    MountingHole,
    Plane,
)
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings
from shared import dimensions

if TYPE_CHECKING:
    from pcb.board.board import Board
    from pcb.board.nets import BoardNet

OUTLINE = BoardOutline(dimensions.PCB_SIZE_MM[0], dimensions.PCB_SIZE_MM[1])
DESIGN_RULES = DesignRules(
    RoutingSettings(
        track_width_mm=0.31,
        clearance_mm=0.30,
        via_diameter_mm=0.9,
        via_drill_mm=0.4,
        edge_clearance_mm=0.5,
    )
)


def standard_via(net: Net, center: Point) -> Via[Net]:
    """A via of the size that the router uses as well."""
    routing = DESIGN_RULES.routing
    return Via(net, center, routing.via_diameter_mm, routing.via_drill_mm)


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
        planes=tuple(Plane(net, layer) for layer, net in PLANES.items()),
        holes=tuple(
            MountingHole(
                f"H{number}",
                board_point(*position),
                dimensions.PCB_MOUNTING_HOLE_DIAMETER_MM,
            )
            for number, position in enumerate(dimensions.PCB_SUPPORT_POSITIONS_MM, 1)
        ),
        labels=labels(),
        lines=grid_lines(),
        fiducials=alignment_marks(),
    )
