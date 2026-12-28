"""The plated holes of a net as conductors between the layers on which its current flows.

The layers are taken to be evenly spaced, because a board file may hold no stack.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from itertools import pairwise

import numpy as np
import pcbnew

from pcb.harness import Net

from .copper_grid import CopperGrid
from .net_copper import copper_stack, net_tracks, pour_zones
from .sheet_network import Barrels

# The least average plating that IPC-6012 class 2 accepts for a hole wall.
PLATING_MM = 0.018
# A hole joins the layers at this many points round its wall.
WALL_POINTS = 8


def face(pad: pcbnew.PAD) -> int:
    """The copper layer on which a part's pin meets its land."""
    return pcbnew.B_Cu if pad.GetParentFootprint().IsFlipped() else pcbnew.F_Cu


def conducting_layers(
    board: pcbnew.BOARD, net: Net, pads: Iterable[pcbnew.PAD]
) -> list[int]:
    """The layers, top to bottom, on which current can enter at a pad or go sideways.

    On all others the net has only rings round its holes.
    """
    used = {face(pad) for pad in pads}
    used |= {z.GetLayer() for z in pour_zones(board) if z.GetNetname() == net.label}
    used |= {
        track.GetLayer()
        for track in net_tracks(board, net.label)
        if not isinstance(track, pcbnew.PCB_VIA)
    }
    return [layer for layer in copper_stack(board) if layer in used]


def barrels(
    board: pcbnew.BOARD,
    holes: Sequence[pcbnew.PAD | pcbnew.PCB_VIA],
    layers: list[int],
    grid: CopperGrid,
) -> Barrels:
    """The walls of the holes, each from one conducting layer to the next.

    They stand in the order of the holes, the points round them and the layers. They conduct
    as if a cube of copper with an edge of 1 mm had 1 siemens.
    """
    stack = copper_stack(board)
    thickness_mm = pcbnew.ToMM(board.GetDesignSettings().GetBoardThickness())
    lengths_mm = [
        thickness_mm * (stack.index(below) - stack.index(above)) / (len(stack) - 1)
        for above, below in pairwise(layers)
    ]
    cells: list[tuple[int, int, int]] = []
    siemens: list[float] = []
    for hole in holes:
        at, drill = hole.GetPosition(), drill_mm(hole)
        radius = pcbnew.FromMM(drill / 2)
        for point in range(WALL_POINTS):
            angle = 2 * math.pi * point / WALL_POINTS
            row, column = grid.cell(
                at.x + radius * math.cos(angle), at.y + radius * math.sin(angle)
            )
            for upper, length_mm in enumerate(lengths_mm):
                cells.append((upper, row, column))
                siemens.append(wall_mm2(drill) / WALL_POINTS / length_mm)
    upper, row, column = np.array(cells, dtype=np.intp).reshape(-1, 3).T
    return Barrels(upper, upper + 1, row, column, np.array(siemens))


def drill_mm(hole: pcbnew.PAD | pcbnew.PCB_VIA) -> float:
    """The drill diameter, or the width of a slot."""
    if isinstance(hole, pcbnew.PCB_VIA):
        return pcbnew.ToMM(hole.GetDrillValue())
    return pcbnew.ToMM(min(hole.GetDrillSize().x, hole.GetDrillSize().y))


def wall_mm2(drill_mm: float) -> float:
    """The copper of a wall, cut across. The plating is taken to grow inwards."""
    return math.pi * PLATING_MM * (drill_mm - PLATING_MM)
