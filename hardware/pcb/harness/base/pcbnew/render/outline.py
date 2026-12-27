"""Turn an outline declaration into native edge graphics.

KiCad recognises board boundaries from graphics on ``Edge.Cuts``. The renderer
emits four line segments for the outer edge and a closed loop of lines and arcs
for each opening, all converted through :func:`native_point`.
"""

from __future__ import annotations

import math

import pcbnew

from ..outline import BoardOutline, Cutout
from ..point import Point
from .units import native_point

type _Arc = tuple[Point, Point, Point]


def render_outline(board: pcbnew.BOARD, outline: BoardOutline) -> None:
    """Draw the board edge and every opening as closed ``Edge.Cuts`` loops.

    The graphics are 0.05 mm wide, but KiCad takes their centre line as the edge.
    KiCad's board parser/DRC still decides whether the saved outline is valid
    for manufacturing.
    """
    x, y = outline.width_mm / 2, outline.height_mm / 2
    corners = (Point(-x, y), Point(x, y), Point(x, -y), Point(-x, -y))
    for start, end in zip(corners, corners[1:] + corners[:1], strict=True):
        _add_line(board, outline, start, end)
    for cutout in outline.cutouts:
        arcs = _corner_arcs(cutout)
        for arc, following in zip(arcs, arcs[1:] + arcs[:1], strict=True):
            _add_arc(board, outline, arc)
            # A side that is all corner, as on a slot, has no straight part.
            if arc[2] != following[0]:
                _add_line(board, outline, arc[2], following[0])


def _corner_arcs(cutout: Cutout) -> tuple[_Arc, ...]:
    """Start, middle and end of each corner arc, clockwise from the top left."""
    radius = cutout.corner_radius_mm
    x, y = cutout.width_mm / 2, cutout.height_mm / 2
    # How far the middle of an arc stays from both sides of its corner.
    inset = radius * (1 - math.sqrt(0.5))
    arcs: list[_Arc] = []
    for right, up in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
        on_side = Point(
            cutout.center.x_mm + right * x, cutout.center.y_mm + up * (y - radius)
        )
        middle = Point(
            cutout.center.x_mm + right * (x - inset),
            cutout.center.y_mm + up * (y - inset),
        )
        on_end = Point(
            cutout.center.x_mm + right * (x - radius), cutout.center.y_mm + up * y
        )
        clockwise_from_side = right * up < 0
        arcs.append(
            (on_side, middle, on_end)
            if clockwise_from_side
            else (on_end, middle, on_side)
        )
    return tuple(arcs)


def _add_line(
    board: pcbnew.BOARD, outline: BoardOutline, start: Point, end: Point
) -> None:
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_SEGMENT)
    edge.SetStart(native_point(start, outline))
    edge.SetEnd(native_point(end, outline))
    _add_edge(board, edge)


def _add_arc(board: pcbnew.BOARD, outline: BoardOutline, arc: _Arc) -> None:
    edge = pcbnew.PCB_SHAPE(board)
    edge.SetShape(pcbnew.SHAPE_T_ARC)
    start, middle, end = (native_point(point, outline) for point in arc)
    edge.SetArcGeometry(start, middle, end)
    _add_edge(board, edge)


def _add_edge(board: pcbnew.BOARD, edge: pcbnew.PCB_SHAPE) -> None:
    edge.SetLayer(pcbnew.Edge_Cuts)
    edge.SetWidth(pcbnew.FromMM(0.05))
    board.Add(edge)
