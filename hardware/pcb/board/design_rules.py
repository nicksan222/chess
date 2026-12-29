"""How fine the copper may be: the board's own limits, and the areas with finer ones."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.placement import board_point
from pcb.board.shop_limits import (
    DRILL,
    HOLE_TO_COPPER,
    OUTSIDE_GAP,
    OUTSIDE_TRACK,
    VIA_RING,
    VIA_TO_VIA,
)
from pcb.components.connectors.display_connector_18_pin import DisplayConnector18Pin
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
# The clock and the data of the screen, the finest tracks of the board. A wider one, this
# close to its ground plane, would match the cable of the screen less (`clock_edges.py`).
# Every net of the strip may have it, so `design_rules_test` holds the others to 0.20 mm.
SCREEN_CLOCK_TRACK_MM = OUTSIDE_TRACK.board_mm
# The I2C bus below the squares. A chip has to pull the whole line low, and a wider track
# would hold more charge (`bus_edges.py`).
BUS_TRACK_MM = 0.15
# How far the bus runs either side of the middle of an expander, and behind the front edge
# of the squares, where it turns towards the expanders.
BUS_HALF_WIDTH_MM, BUS_LANES_DEPTH_MM = 1.0, 10.0

# The strip's rules reach a little past it, so that a planned track that ends at the first
# row of squares still lies wholly inside. No part of the squares stands that close.
STRIP_RULES_REACH_MM = 2.0


def strip_rules() -> RuleArea:
    """Finer copper between the Pi and its neighbours, finest for the clock of the screen."""
    board = dimensions.PCB_OUTLINE_MM
    corner = board_point(board.x0, board.y0)
    opposite = board_point(
        board.x1, -dimensions.PLAYING_SPAN_MM / 2 + STRIP_RULES_REACH_MM
    )
    return RuleArea(
        "Strip",
        (corner.x_mm, corner.y_mm, opposite.x_mm, opposite.y_mm),
        track_width_mm=SCREEN_CLOCK_TRACK_MM,
        clearance_mm=0.20,
        via_diameter_mm=0.6,
        via_drill_mm=0.3,
    )


def _bus_areas(board: Board) -> tuple[RuleArea, ...]:
    """Finer tracks, and nothing else finer, along the I2C bus below the squares."""
    places = [expander.placement for expander in board.sensor_banks.values()]
    west, east = (pick(place.x_mm for place in places) for pick in (min, max))
    front = board_point(0, -dimensions.PLAYING_SPAN_MM / 2).y_mm - BUS_HALF_WIDTH_MM
    rear = max(place.y_mm for place in places) + gpio_expander_8_bit.AREA_HALF_HEIGHT_MM

    def area(name: str, left: float, right: float, top: float) -> RuleArea:
        return RuleArea(
            name,
            (left - BUS_HALF_WIDTH_MM, front, right, top),
            track_width_mm=BUS_TRACK_MM,
            clearance_mm=BOARD_COPPER.clearance_mm,
            via_diameter_mm=BOARD_COPPER.via_diameter_mm,
            via_drill_mm=BOARD_COPPER.via_drill_mm,
        )

    return (
        area(
            "Bus lanes", west, dimensions.PCB_SIZE_MM[0] / 2, front + BUS_LANES_DEPTH_MM
        ),
        area("Bus west", west, west + BUS_HALF_WIDTH_MM, rear),
        area("Bus east", east, east + BUS_HALF_WIDTH_MM, rear),
    )


def design_rules(board: Board) -> DesignRules:
    """The limits for the router and for KiCad, once the parts have their places."""
    display = board.strip_parts[ComponentReference.DISPLAY_CONNECTOR]
    assert isinstance(display, DisplayConnector18Pin)
    return DesignRules(
        BOARD_COPPER,
        # The finest sizes of the board. Its smallest gap and ring are at the cable of the
        # screen, and `shop_limits.py` says who makes that.
        hole_clearance_mm=HOLE_TO_COPPER.board_mm,
        hole_to_hole_mm=VIA_TO_VIA.board_mm,
        minimum_drill_mm=DRILL.board_mm,
        process_track_width_mm=OUTSIDE_TRACK.board_mm,
        process_clearance_mm=OUTSIDE_GAP.board_mm,
        process_annular_ring_mm=VIA_RING.board_mm,
        # Where areas overlap the last one holds, so the largest comes first.
        areas=(
            *_bus_areas(board),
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
