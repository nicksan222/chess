"""Readable copper choices. Components already own the electrical connections.

Each module declares the copper of one subject. This package puts the declarations in
the order in which the router applies them: earlier copper is an obstacle to later.
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from pcb.board.stackup import PLANES
from pcb.board.wiring.controls import button_routes
from pcb.board.wiring.leds import chain_copper
from pcb.board.wiring.power import bias_copper, fanout_exclusions, power_copper
from pcb.board.wiring.sensing import bus_routes, sense_routes
from pcb.board.wiring.strip import strip_paths, strip_routes
from pcb.harness import NetRoute, RouteStage, RoutingPlan

if TYPE_CHECKING:
    from pcb.board.board import Board


def signal_routes(board: Board) -> tuple[NetRoute, ...]:
    """The nets that the router connects by itself, within these choices."""
    return (
        *strip_routes(),
        *button_routes(board),
        *bus_routes(),
        *sense_routes(board),
    )


def routing_plan(board: Board) -> RoutingPlan:
    chain = chain_copper(board)
    return RoutingPlan(
        root_reference=board.host_header.reference,
        power_nets=tuple(PLANES.values()),
        power_exclusions=fanout_exclusions(board),
        stages=(
            power_copper(board),
            replace(chain, paths=(*strip_paths(board), *chain.paths)),
            RouteStage(nets=board.wiring),
            bias_copper(board),
        ),
    )
