"""The board stays inside what JLCPCB makes.

KiCad's rule check covers tracks, gaps and vias with the board's own limits, so here these
only have to be no finer than the shop's; so are the gaps around unplated holes. For the
plated holes of parts the shop asks for more, so they are measured on the routed board.

The limits are those for multilayer boards with 1 oz of copper outside, read on 2026-12-27
from jlcpcb.com/capabilities/pcb-capabilities.
"""

from collections.abc import Iterable
from itertools import combinations
from pathlib import Path

import pcbnew

from pcb.board.board import Board
from pcb.board.layout import OUTLINE

SHOP_TRACK_MM = SHOP_GAP_MM = 0.09
SHOP_VIA_DRILL_MM, SHOP_VIA_RING_MM = 0.15, 0.05
SHOP_VIA_HOLE_TO_COPPER_MM = SHOP_VIA_HOLE_TO_HOLE_MM = 0.20
SHOP_EDGE_MM = 0.20
SHOP_LARGEST_MM = (586, 656)

SHOP_PART_RING_MM = 0.15
SHOP_PART_HOLE_TO_COPPER_MM = 0.30
SHOP_PART_HOLE_TO_HOLE_MM = 0.45

type Copper = tuple[str, pcbnew.SHAPE]


def test_the_rules_are_no_finer_than_the_shop_makes() -> None:
    rules = Board().design_rules
    assert rules.process_track_width_mm >= SHOP_TRACK_MM
    assert rules.process_clearance_mm >= SHOP_GAP_MM
    assert rules.process_annular_ring_mm >= SHOP_VIA_RING_MM
    assert rules.minimum_drill_mm >= SHOP_VIA_DRILL_MM
    assert rules.hole_clearance_mm >= SHOP_VIA_HOLE_TO_COPPER_MM
    assert rules.hole_to_hole_mm >= SHOP_VIA_HOLE_TO_HOLE_MM
    assert rules.routing.edge_clearance_mm >= SHOP_EDGE_MM
    assert OUTLINE.width_mm <= SHOP_LARGEST_MM[0]
    assert OUTLINE.height_mm <= SHOP_LARGEST_MM[1]


def drilled_pads(board: pcbnew.BOARD) -> list[pcbnew.PAD]:
    return [
        pad
        for footprint in board.GetFootprints()
        for pad in footprint.Pads()
        if pad.HasHole()
    ]


def name(pad: pcbnew.PAD) -> str:
    return f"{pad.GetParentFootprint().GetReference()}.{pad.GetNumber()}"


def copper_on(board: pcbnew.BOARD, layer: int) -> Iterable[Copper]:
    """Every net's copper on a layer."""
    pads = (pad for footprint in board.GetFootprints() for pad in footprint.Pads())
    for item in (*board.GetTracks(), *pads):
        if item.IsOnLayer(layer):
            yield item.GetNetname(), item.GetEffectiveShape(layer)
    for zone in board.Zones():
        if zone.IsOnLayer(layer) and not zone.GetIsRuleArea():
            yield zone.GetNetname(), zone.GetFilledPolysList(layer)


def is_plated(pad: pcbnew.PAD) -> bool:
    return pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH


def thin_rings(board: pcbnew.BOARD) -> set[str]:
    def ring_mm(pad: pcbnew.PAD) -> float:
        size, hole = pad.GetSize(), pad.GetDrillSize()
        return pcbnew.ToMM(min(size.x - hole.x, size.y - hole.y)) / 2

    plated = (pad for pad in drilled_pads(board) if is_plated(pad))
    return {name(pad) for pad in plated if ring_mm(pad) < SHOP_PART_RING_MM}


def crowded_holes(board: pcbnew.BOARD) -> set[str]:
    """Plated holes too close to another net's copper, and holes too close to each other."""
    pads = drilled_pads(board)
    copper_gap = pcbnew.FromMM(SHOP_PART_HOLE_TO_COPPER_MM)
    hole_gap = pcbnew.FromMM(SHOP_PART_HOLE_TO_HOLE_MM)
    plated = [
        (name(pad), pad.GetNetname(), pad.GetEffectiveHoleShape())
        for pad in pads
        if is_plated(pad)
    ]
    found = {
        hole
        for layer in board.GetEnabledLayers().CuStack()
        for net, copper in copper_on(board, layer)
        for hole, own_net, shape in plated
        if net != own_net and copper.Collide(shape, copper_gap)
    }
    for one, other in combinations(pads, 2):
        if one.GetEffectiveHoleShape().Collide(other.GetEffectiveHoleShape(), hole_gap):
            found |= {name(one), name(other)}
    return found


def test_the_holes_of_all_parts_have_room(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    assert not thin_rings(board)
    assert not crowded_holes(board)


def test_a_thin_ring_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    pad = next(pad for pad in drilled_pads(board) if name(pad) == "J1.1")
    hole = pad.GetDrillSize()
    pad.SetSize(pcbnew.VECTOR2I(hole.x + pcbnew.FromMM(0.2), hole.y))
    assert thin_rings(board) == {"J1.1"}


def test_crowded_holes_are_found(routed_file: Path) -> None:
    """A signal track beside a pin, and two pins on top of each other."""
    board = pcbnew.LoadBoard(str(routed_file))
    pads = {name(pad): pad for pad in drilled_pads(board)}
    track = next(
        item for item in board.GetTracks() if not isinstance(item, pcbnew.PCB_VIA)
    )
    track.SetStart(pads["J7.1"].GetPosition())
    track.SetEnd(pads["J7.1"].GetPosition())
    pads["J8.3"].SetPosition(pads["J8.2"].GetPosition())
    assert {"J7.1", "J8.2", "J8.3"} <= crowded_holes(board)
