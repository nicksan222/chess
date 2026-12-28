"""Read the copper of one net back from a finished board.

The checks beside this module measure what will be made: the filled planes, pads,
tracks and vias of the board file, not the declarations that led to them. Nets are
named by their label, because that is all a board file knows.
"""

from collections.abc import Iterator

import pcbnew

from pcb.harness import Point

# How far a drawn polygon may lie inside a true arc: a micrometre of copper.
ARC_ERROR_NM = 1000


def copper_stack(board: pcbnew.BOARD) -> tuple[int, ...]:
    """The board's copper layers from top to bottom, as KiCad layer ids."""
    return tuple(board.GetEnabledLayers().CuStack())


def pour_zones(board: pcbnew.BOARD) -> Iterator[pcbnew.ZONE]:
    """Every zone that holds copper; a rule area only selects or forbids."""
    return (zone for zone in board.Zones() if not zone.GetIsRuleArea())


def net_pads(board: pcbnew.BOARD, net: str) -> Iterator[pcbnew.PAD]:
    """Every land that belongs to a net."""
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if pad.GetNetname() == net:
                yield pad


def net_tracks(board: pcbnew.BOARD, net: str) -> Iterator[pcbnew.PCB_TRACK]:
    """Every track and via of a net."""
    return (track for track in board.GetTracks() if track.GetNetname() == net)


def plated_holes(
    board: pcbnew.BOARD, net: str
) -> Iterator[pcbnew.PAD | pcbnew.PCB_VIA]:
    """Everything that carries a net from one face of the board to the other."""
    for pad in net_pads(board, net):
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH:
            yield pad
    for track in net_tracks(board, net):
        if isinstance(track, pcbnew.PCB_VIA):
            yield track


def layer_copper(board: pcbnew.BOARD, net: str, layer: int) -> pcbnew.SHAPE_POLY_SET:
    """All copper of a net on one layer, merged into separate pieces.

    A pad or via counts as solid: the metal in its hole replaces the copper that
    the drill took away.
    """
    copper = pcbnew.SHAPE_POLY_SET()
    for zone in pour_zones(board):
        if zone.GetNetname() == net and zone.IsOnLayer(layer):
            copper.Append(zone.GetFilledPolysList(layer))
    for item in (*net_pads(board, net), *net_tracks(board, net)):
        if item.IsOnLayer(layer):
            item.TransformShapeToPolygon(
                copper, layer, 0, ARC_ERROR_NM, pcbnew.ERROR_INSIDE
            )
    copper.Simplify()
    return copper


def board_point(board: pcbnew.BOARD, at: pcbnew.VECTOR2I) -> Point:
    """A KiCad position in the harness's board-centred millimetres."""
    centre = board.GetBoardEdgesBoundingBox().GetCenter()
    return Point(pcbnew.ToMM(at.x - centre.x), pcbnew.ToMM(centre.y - at.y))


def place(board: pcbnew.BOARD, at: pcbnew.VECTOR2I) -> str:
    """The same position as text for an error message."""
    point = board_point(board, at)
    return f"({point.x_mm:.2f}, {point.y_mm:.2f})"
