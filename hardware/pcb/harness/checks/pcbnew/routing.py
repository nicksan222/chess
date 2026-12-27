"""Require physical copper inputs before deriving routed SPICE models."""

import pcbnew

from pcb.harness.base.spice.render.program import SimulationUnavailable

from .net_copper import pour_zones


def require_routed_copper(board: pcbnew.BOARD, plane_nets: tuple[str, ...]) -> None:
    """An absent route or plane is unavailable data, never a zero-ohm model."""
    if not tuple(board.GetTracks()):
        raise SimulationUnavailable(
            "the new board has no routed copper; routing-dependent SPICE checks are blocked"
        )
    for net in plane_nets:
        zones = tuple(zone for zone in pour_zones(board) if zone.GetNetname() == net)
        if not zones or any(
            zone.GetFilledPolysList(zone.GetLayer()).Area() <= 0 for zone in zones
        ):
            raise SimulationUnavailable(f"the new board has no filled {net} plane")
