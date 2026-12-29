"""The board stays inside what PCBWay makes regularly, but for the pads of one chip.

KiCad's rule check covers tracks, gaps and vias with the board's own limits, so here these
only have to be the ones of the table in `shop_limits.py`; so are the gaps around unplated
holes. The holes and pads of parts are measured on the routed board.
"""

from collections.abc import Iterable
from dataclasses import replace
from itertools import combinations
from pathlib import Path
from typing import cast

import pcbnew

from pcb.board import shop_limits
from pcb.board.board import Board
from pcb.board.layout import OUTLINE
from pcb.board.shop_limits import (
    DRILL,
    EDGE,
    HOLE_TO_COPPER,
    INSIDE_GAP,
    LARGEST_BOARD_MM,
    OUTSIDE_GAP,
    OUTSIDE_TRACK,
    PART_HOLE_TO_HOLE,
    PART_RING,
    PLATED_SLOT,
    SLOT_RATIO,
    SMT_PAD_WIDTH,
    THICKEST_BOARD_MM,
    VIA_RING,
    VIA_TO_VIA,
    ShopLimit,
)
from shared import dimensions
from shared.electronics.references import ComponentReference as Ref

MICROMETRE = 0.001

type Copper = tuple[str, pcbnew.SHAPE]


def test_every_size_but_one_is_a_regular_one() -> None:
    named = cast(dict[str, object], vars(shop_limits))
    limits = [limit for limit in named.values() if isinstance(limit, ShopLimit)]
    assert OUTSIDE_GAP in limits
    assert [limit for limit in limits if not limit.is_regular] == [SMT_PAD_WIDTH]
    assert SMT_PAD_WIDTH.board_mm >= SMT_PAD_WIDTH.advanced_mm
    assert not replace(OUTSIDE_GAP, board_mm=0.15).is_regular


def test_the_rule_check_holds_the_sizes_of_the_table() -> None:
    rules = Board().design_rules
    assert rules.process_track_width_mm == OUTSIDE_TRACK.board_mm
    assert rules.process_clearance_mm == OUTSIDE_GAP.board_mm == INSIDE_GAP.board_mm
    assert rules.process_annular_ring_mm == VIA_RING.board_mm
    assert rules.minimum_drill_mm == DRILL.board_mm
    assert rules.hole_clearance_mm == HOLE_TO_COPPER.board_mm
    assert rules.hole_to_hole_mm == VIA_TO_VIA.board_mm
    assert rules.routing.edge_clearance_mm == EDGE.board_mm


def test_the_board_is_neither_too_large_nor_too_thick() -> None:
    assert OUTLINE.width_mm <= LARGEST_BOARD_MM[0]
    assert OUTLINE.height_mm <= LARGEST_BOARD_MM[1]
    assert dimensions.PCB_THICKNESS_MM <= THICKEST_BOARD_MM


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


def plated_pads(board: pcbnew.BOARD) -> list[pcbnew.PAD]:
    return [
        pad
        for pad in drilled_pads(board)
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
    ]


def thin_rings(board: pcbnew.BOARD, least_mm: float) -> set[str]:
    def ring_mm(pad: pcbnew.PAD) -> float:
        size, hole = pad.GetSize(), pad.GetDrillSize()
        return pcbnew.ToMM(min(size.x - hole.x, size.y - hole.y)) / 2

    return {name(pad) for pad in plated_pads(board) if ring_mm(pad) < least_mm}


def is_slot(pad: pcbnew.PAD) -> bool:
    hole = pad.GetDrillSize()
    return hole.x != hole.y


def poor_slots(board: pcbnew.BOARD) -> set[str]:
    """Slots that are too narrow, or too short for their width."""
    found = set[str]()
    for pad in filter(is_slot, drilled_pads(board)):
        hole = pad.GetDrillSize()
        width_mm, length_mm = sorted((pcbnew.ToMM(hole.x), pcbnew.ToMM(hole.y)))
        if width_mm < PLATED_SLOT.regular_mm or length_mm < SLOT_RATIO * width_mm:
            found.add(name(pad))
    return found


def holes_near_copper(board: pcbnew.BOARD) -> set[str]:
    """Plated holes of parts too close to another net's copper, on every layer."""
    gap = pcbnew.FromMM(HOLE_TO_COPPER.board_mm)
    holes = [
        (name(pad), pad.GetNetname(), pad.GetEffectiveHoleShape())
        for pad in plated_pads(board)
    ]
    return {
        hole
        for layer in board.GetEnabledLayers().CuStack()
        for net, copper in copper_on(board, layer)
        for hole, own_net, shape in holes
        if net != own_net and copper.Collide(shape, gap)
    }


def crowded_holes(board: pcbnew.BOARD, least_mm: float) -> set[str]:
    """Holes of parts that are too close to each other."""
    gap = pcbnew.FromMM(least_mm)
    return {
        name(pad)
        for one, other in combinations(drilled_pads(board), 2)
        if one.GetEffectiveHoleShape().Collide(other.GetEffectiveHoleShape(), gap)
        for pad in (one, other)
    }


def test_the_holes_of_all_parts_are_those_of_the_table(routed_file: Path) -> None:
    """Nothing is finer than the table says, and something is just as fine."""
    board = pcbnew.LoadBoard(str(routed_file))
    for find, limit in ((thin_rings, PART_RING), (crowded_holes, PART_HOLE_TO_HOLE)):
        assert not find(board, limit.board_mm - MICROMETRE)
        assert find(board, limit.board_mm + MICROMETRE)
    slots = [pad.GetDrillSize() for pad in filter(is_slot, drilled_pads(board))]
    narrowest = min(min(slot.x, slot.y) for slot in slots)
    assert pcbnew.ToMM(narrowest) == PLATED_SLOT.board_mm
    assert not poor_slots(board)
    assert not holes_near_copper(board)


def narrow_pads(board: pcbnew.BOARD, least_mm: float) -> list[str]:
    """Pads for soldering, without a hole, that are narrower than this."""

    return [name(pad) for pad in soldered_pads(board) if is_narrower(pad, least_mm)]


def is_narrower(pad: pcbnew.PAD, least_mm: float) -> bool:
    """Whether some part of a pad, such as one arm of an L, is narrower than this.

    Half of the width is taken from every edge and given back. A narrow part does not return.
    """
    copper = pcbnew.SHAPE_POLY_SET()
    layer = next(iter(pad.GetLayerSet().CuStack()))
    pad.TransformShapeToPolygon(copper, layer, 0, 1000, pcbnew.ERROR_INSIDE)
    whole = copper.Area()
    for step in (-1, 1):
        reach = step * pcbnew.FromMM(least_mm / 2)
        copper.Inflate(reach, pcbnew.CORNER_STRATEGY_ALLOW_ACUTE_CORNERS, 1000)
    return copper.Area() < 0.99 * whole


def soldered_pads(board: pcbnew.BOARD) -> list[pcbnew.PAD]:
    """Without the openings of the stencil, which KiCad keeps as pads without copper."""
    return [
        pad
        for footprint in board.GetFootprints()
        for pad in footprint.Pads()
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD and not pad.IsAperturePad()
    ]


def test_only_eight_pads_of_the_efuse_are_narrower_than_regular(
    routed_file: Path,
) -> None:
    """Its four middle pads, and the arms of its four corner pads."""
    board = pcbnew.LoadBoard(str(routed_file))
    assert not narrow_pads(board, SMT_PAD_WIDTH.board_mm - MICROMETRE)
    narrow = narrow_pads(board, SMT_PAD_WIDTH.regular_mm - MICROMETRE)
    assert len(narrow) == 8
    assert {pad.partition(".")[0] for pad in narrow} == {Ref.INPUT_EFUSE}


def test_a_narrow_pad_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    pad = next(pad for pad in soldered_pads(board) if name(pad) == "U5.3")
    pad.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.24), pcbnew.FromMM(1.55)))
    assert narrow_pads(board, SMT_PAD_WIDTH.board_mm - MICROMETRE) == ["U5.3"]


def test_a_thin_ring_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    pad = next(pad for pad in drilled_pads(board) if name(pad) == "J1.1")
    hole = pad.GetDrillSize()
    pad.SetSize(pcbnew.VECTOR2I(hole.x + pcbnew.FromMM(0.5), hole.y))
    assert thin_rings(board, PART_RING.regular_mm) == {"J1.1"}


def test_crowded_holes_are_found(routed_file: Path) -> None:
    """A signal track beside a pin, and two pins on top of each other."""
    board = pcbnew.LoadBoard(str(routed_file))
    pads = {name(pad): pad for pad in drilled_pads(board)}
    track = next(
        item for item in board.GetTracks() if not isinstance(item, pcbnew.PCB_VIA)
    )
    track.SetStart(pads["J7.1"].GetPosition())
    track.SetEnd(pads["J7.1"].GetPosition())
    assert "J7.1" in holes_near_copper(board)
    pads["J8.3"].SetPosition(pads["J8.2"].GetPosition())
    assert crowded_holes(board, PART_HOLE_TO_HOLE.regular_mm) == {"J8.2", "J8.3"}


def test_a_slot_that_is_too_narrow_or_too_short_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    pads = {name(pad): pad for pad in drilled_pads(board)}
    for slot, width_mm, length_mm in (("J6.SH1", 0.4, 1.7), ("J6.SH2", 0.6, 1.1)):
        size = pcbnew.VECTOR2I(pcbnew.FromMM(width_mm), pcbnew.FromMM(length_mm))
        pads[slot].SetDrillSize(size)
    assert poor_slots(board) == {"J6.SH1", "J6.SH2"}
