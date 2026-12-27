"""Readable copper choices. Components already own the electrical connections.

Each module declares the copper of one subject. This package puts the declarations in
the order in which the router applies them: earlier copper is an obstacle to later.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.stackup import PLANE_NETS
from pcb.board.wiring.leds import chain_copper
from pcb.board.wiring.sensing import bus_copper, sense_copper
from pcb.board.wiring.strip import strip_copper
from pcb.harness import RoutingPlan
from shared.electronics.base import ComponentReference as Ref

if TYPE_CHECKING:
    from pcb.board.board import Board


def routing_plan(board: Board) -> RoutingPlan:
    return RoutingPlan(
        root_reference=board.host_header.reference,
        power_nets=PLANE_NETS,
        power_exclusions=(
            Ref.LED_LEVEL_SHIFTER,
            Ref.LED_LEVEL_SHIFTER_BYPASS,
            Ref.LED_SWITCH_OUTPUT,
            "TP14",
        ),
        stages=(
            strip_copper(),
            chain_copper(board),
            sense_copper(board),
            bus_copper(board),
        ),
    )
