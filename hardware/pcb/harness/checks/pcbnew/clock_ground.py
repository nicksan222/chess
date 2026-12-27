"""Check that the return current of a fast signal can follow its track.

The return current of a clock flows in the ground plane right beside its track. A
gap in that copper forces it round the gap, and the wider loop radiates and picks
up noise. A round hole under a track is harmless and a slot across it is not, so
the width of a gap says little. What counts is the detour: the ground must join up
again within ``reach_mm`` of the track.
"""

import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass

import pcbnew

from pcb.harness import Net

from .net_copper import (
    ARC_ERROR_NM,
    copper_stack,
    layer_copper,
    net_tracks,
    place,
    plated_holes,
)


def check_clock_return(
    board: pcbnew.BOARD, clocks: tuple[Net, ...], ground: Net, reach_mm: float = 2.0
) -> None:
    """Reject a clock whose ground is missing, cut, or not carried along.

    On a layer next to the track, no more than ``reach_mm`` in a row may lack ground
    copper, and the ground under one stretch of track must be a single piece within
    ``reach_mm`` of it. Where the clock changes layer, a ground via or plated ground
    hole must stand within ``reach_mm``, centre to centre. This is geometry only: it
    does not predict emissions or signal quality.
    """
    problems = [*_beside(board, clocks, ground, reach_mm)]
    ground_holes = tuple(plated_holes(board, ground.label))
    problems.extend(
        f"{clock.label} changes layer at {place(board, at)}: "
        f"no {ground.label} via within {reach_mm} mm"
        for clock in clocks
        for at in _layer_changes(board, clock.label)
        if all(_distance_mm(at, hole) > reach_mm for hole in ground_holes)
    )
    if problems:
        raise ValueError("clock return is broken: " + "; ".join(problems))


def check_ground_beside(
    board: pcbnew.BOARD, nets: tuple[Net, ...], ground: Net, reach_mm: float
) -> None:
    """Hold slow signals to the first half of the rule for clocks.

    Their return may change planes at some distance, but a slot across them, cut by a
    track or by the merged clearances of a row of vias, is a fault as well.
    """
    problems = [*_beside(board, nets, ground, reach_mm)]
    if problems:
        raise ValueError("signals have no ground beside them: " + "; ".join(problems))


def _beside(
    board: pcbnew.BOARD, nets: tuple[Net, ...], ground: Net, reach_mm: float
) -> Iterator[str]:
    """Every place where a track of these nets lacks sound ground on both sides."""
    if not math.isfinite(reach_mm) or reach_mm <= 0:
        raise ValueError("ground beside a track needs a positive reach")
    stack = copper_stack(board)
    planes = {layer: layer_copper(board, ground.label, layer) for layer in stack}
    for net in nets:
        tracks = _straight_tracks(board, net.label)
        if not tracks:
            yield f"{net.label} has no routed track"
        for index, layer in enumerate(stack):
            beside = [
                planes[stack[other]]
                for other in (index - 1, index + 1)
                if 0 <= other < len(stack)
            ]
            on_layer = [track for track in tracks if track.GetLayer() == layer]
            for gap in _gaps(on_layer, beside, reach_mm):
                where = f"{board.GetLayerName(layer)} at {place(board, gap.at)}"
                yield f"{net.label} on {where}: {gap.text}"


@dataclass(frozen=True)
class _Gap:
    """What is wrong with the ground beside one stretch of track, and where."""

    bare_mm: float
    text: str
    at: pcbnew.VECTOR2I


def _gaps(
    tracks: list[pcbnew.PCB_TRACK],
    planes: list[pcbnew.SHAPE_POLY_SET],
    reach_mm: float,
) -> Iterator[_Gap]:
    """The stretches of track without a sound ground plane on either side.

    One neighbour is enough. If both fail, the one with more ground is reported.
    """
    if not tracks:
        return
    copper = pcbnew.SHAPE_POLY_SET()
    by_width: dict[float, pcbnew.SHAPE_POLY_SET] = {}
    for track in tracks:
        width_mm = pcbnew.ToMM(track.GetWidth())
        for drawn in (copper, by_width.setdefault(width_mm, pcbnew.SHAPE_POLY_SET())):
            track.TransformShapeToPolygon(
                drawn, track.GetLayer(), 0, ARC_ERROR_NM, pcbnew.ERROR_INSIDE
            )
    for drawn in (copper, *by_width.values()):
        drawn.Simplify()
    for index in range(copper.OutlineCount()):
        stretch = copper.UnitSet(index)
        gaps = [_gap(stretch, by_width, plane, reach_mm) for plane in planes]
        found = [gap for gap in gaps if gap is not None]
        if len(found) == len(planes):
            yield min(found, key=lambda gap: gap.bare_mm)


def _length_mm(
    piece: pcbnew.SHAPE_POLY_SET, by_width: Mapping[float, pcbnew.SHAPE_POLY_SET]
) -> float:
    """The length of a piece of track, which is area over width round any bend."""
    length_mm = 0.0
    for width_mm, drawn in by_width.items():
        part = pcbnew.SHAPE_POLY_SET(piece)
        part.BooleanIntersection(drawn)
        length_mm += part.Area() / 1e12 / width_mm
    return length_mm


def _gap(
    stretch: pcbnew.SHAPE_POLY_SET,
    by_width: Mapping[float, pcbnew.SHAPE_POLY_SET],
    plane: pcbnew.SHAPE_POLY_SET,
    reach_mm: float,
) -> _Gap | None:
    """Judge connected track copper against one ground layer.

    ``by_width`` holds the clock's tracks on the layer, grouped by their width.
    """
    bare = pcbnew.SHAPE_POLY_SET(stretch)
    bare.BooleanSubtract(plane)
    at, bare_mm = pcbnew.VECTOR2I(stretch.Outline(0).CPoint(0)), 0.0
    for index in range(bare.OutlineCount()):
        length_mm = _length_mm(bare.UnitSet(index), by_width)
        if length_mm > bare_mm:
            at, bare_mm = bare.Outline(index).BBox().GetCenter(), length_mm
    if bare_mm > reach_mm:
        return _Gap(bare_mm, f"{bare_mm:.1f} mm of track without ground", at)
    near = pcbnew.SHAPE_POLY_SET(stretch)
    near.Inflate(
        pcbnew.FromMM(reach_mm), pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS, ARC_ERROR_NM
    )
    near.BooleanIntersection(plane)
    pieces = 0
    for index in range(near.OutlineCount()):
        under = near.UnitSet(index)
        under.BooleanIntersection(stretch)
        pieces += under.Area() > 0
    if pieces > 1:
        text = f"the ground under it is cut and does not join within {reach_mm} mm"
        return _Gap(bare_mm, text, at)
    return None


def _straight_tracks(board: pcbnew.BOARD, net: str) -> list[pcbnew.PCB_TRACK]:
    return [
        track
        for track in net_tracks(board, net)
        if not isinstance(track, pcbnew.PCB_VIA)
    ]


def _layer_changes(board: pcbnew.BOARD, net: str) -> Iterator[pcbnew.VECTOR2I]:
    """The holes at which tracks of more than one layer meet."""
    tracks = _straight_tracks(board, net)
    for hole in plated_holes(board, net):
        layers = {
            track.GetLayer()
            for track in tracks
            if hole.GetEffectiveShape(track.GetLayer()).Collide(
                track.GetEffectiveShape(track.GetLayer()), 0
            )
        }
        if len(layers) > 1:
            yield hole.GetPosition()


def _distance_mm(at: pcbnew.VECTOR2I, hole: pcbnew.PAD | pcbnew.PCB_VIA) -> float:
    centre = hole.GetPosition()
    return pcbnew.ToMM(math.hypot(centre.x - at.x, centre.y - at.y))
