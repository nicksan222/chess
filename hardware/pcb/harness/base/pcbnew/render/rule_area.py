"""Draw the named areas that KiCad's custom rules refer to."""

from pathlib import Path

import pcbnew

from ...circuit import Circuit
from ...net import Net
from ..design_rules import RuleArea
from ..point import Point
from .identity import normalize_board_uuids
from .units import native_point


def draw_rule_areas[BoardNet: Net](
    circuit: Circuit[BoardNet], areas: tuple[RuleArea, ...], path: Path
) -> None:
    """Add one unfilled zone per area to a saved board.

    The zones forbid nothing. They only give the rules a shape to test against,
    on every copper layer, because a through via belongs to all of them.
    """
    outline = circuit.outline
    if outline is None:
        raise ValueError("rule areas need a board outline")
    board = pcbnew.LoadBoard(str(path))
    for area in areas:
        area.require_on(outline)
        left, bottom, right, top = area.area
        zone = pcbnew.ZONE(board)
        zone.SetIsRuleArea(True)
        zone.SetZoneName(area.name)
        zone.SetLayerSet(pcbnew.LSET.AllCuMask(circuit.layout.copper_layers))
        zone.SetDoNotAllowCopperPour(False)
        zone.SetDoNotAllowFootprints(False)
        zone.SetDoNotAllowPads(False)
        zone.SetDoNotAllowTracks(False)
        zone.SetDoNotAllowVias(False)
        zone.Outline().NewOutline()
        for corner in (
            Point(left, bottom),
            Point(right, bottom),
            Point(right, top),
            Point(left, top),
        ):
            position = native_point(corner, outline)
            zone.Outline().Append(position.x, position.y)
        board.Add(zone)
    if not pcbnew.SaveBoard(str(path), board):
        raise OSError(f"could not save rule areas: {path}")
    normalize_board_uuids(board, path)
