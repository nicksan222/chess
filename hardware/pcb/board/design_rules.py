"""How fine the copper may be: the board's own limits, and the areas with finer ones."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.placement import board_point
from pcb.components.connectors.display_connector_18_pin import (
    ESCAPE_GAP_MM,
    ESCAPE_VIA_DRILL_MM,
    ESCAPE_VIA_MM,
    DisplayConnector18Pin,
)
from pcb.components.gpio_expanders import gpio_expander_8_bit
from pcb.harness import Net, Point, Via
from pcb.harness.base.pcbnew.design_rules import DesignRules, RuleArea
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings
from shared import dimensions
from shared.electronics.references import ComponentReference

if TYPE_CHECKING:
    from pcb.board.board import Board

BOARD_COPPER = RoutingSettings(
    track_width_mm=0.31,
    clearance_mm=0.30,
    via_diameter_mm=0.9,
    via_drill_mm=0.4,
    edge_clearance_mm=dimensions.PCB_COPPER_EDGE_CLEARANCE_MM,
)
# The strip's rules reach a little past it, so that a planned track that ends at the first
# row of squares still lies wholly inside. No part of the squares stands that close.
STRIP_RULES_REACH_MM = 2.0


def strip_rules() -> RuleArea:
    """Data sheet section 4: finer tracks and vias between the Pi and its neighbours."""
    board = dimensions.PCB_OUTLINE_MM
    corner = board_point(board.x0, board.y0)
    opposite = board_point(
        board.x1, -dimensions.PLAYING_SPAN_MM / 2 + STRIP_RULES_REACH_MM
    )
    return RuleArea(
        "Strip",
        (corner.x_mm, corner.y_mm, opposite.x_mm, opposite.y_mm),
        track_width_mm=0.20,
        clearance_mm=0.20,
        via_diameter_mm=0.6,
        via_drill_mm=0.3,
    )


def design_rules(board: Board) -> DesignRules:
    """The limits for the router and for KiCad, once the parts have their places."""
    display = board.strip_parts[ComponentReference.DISPLAY_CONNECTOR]
    assert isinstance(display, DisplayConnector18Pin)
    return DesignRules(
        BOARD_COPPER,
        # The gap and the via ring at the cable of the screen, the finest on the board.
        process_clearance_mm=ESCAPE_GAP_MM,
        process_annular_ring_mm=round((ESCAPE_VIA_MM - ESCAPE_VIA_DRILL_MM) / 2, 6),
        # Where areas overlap the last one holds, so the largest comes first.
        areas=(
            strip_rules(),
            *(
                gpio_expander_8_bit.escape_area(f"Expander {bank}", expander.placement)
                for bank, expander in board.sensor_banks.items()
            ),
            display.escape_area(),
        ),
    )


def standard_via(net: Net, center: Point) -> Via[Net]:
    """A via of the size that the router uses as well."""
    return Via(net, center, BOARD_COPPER.via_diameter_mm, BOARD_COPPER.via_drill_mm)
