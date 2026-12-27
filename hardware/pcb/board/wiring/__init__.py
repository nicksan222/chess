"""Readable copper choices. Components already own the electrical connections.

Each module declares the copper of one subject. This package puts the declarations in
the order in which the router applies them: earlier copper is an obstacle to later.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.stackup import PLANE_NETS
from pcb.board.wiring import led_supply, power_entry
from pcb.board.wiring.copper import StripPads
from pcb.board.wiring.display import display_copper
from pcb.board.wiring.led_supply import led_supply_copper
from pcb.board.wiring.leds import chain_copper
from pcb.board.wiring.power_entry import power_entry_copper
from pcb.board.wiring.sensing import bus_copper, sense_copper
from pcb.board.wiring.stitching import stitching
from pcb.board.wiring.strip import strip_copper
from pcb.harness import RoutingPlan

if TYPE_CHECKING:
    from pcb.board.board import Board


def routing_plan(board: Board) -> RoutingPlan:
    led_supply_probe = StripPads(board).probe(BoardNet.LED_5V).endpoint.reference
    return RoutingPlan(
        root_reference=board.host_header.reference,
        power_nets=PLANE_NETS,
        power_exclusions=(
            *power_entry.HAND_WIRED_PARTS,
            *led_supply.HAND_WIRED_PARTS,
            led_supply_probe,
        ),
        stages=(
            strip_copper(),
            display_copper(board),
            power_entry_copper(board),
            led_supply_copper(board),
            chain_copper(board),
            sense_copper(board),
            bus_copper(board),
            stitching(),
        ),
    )
