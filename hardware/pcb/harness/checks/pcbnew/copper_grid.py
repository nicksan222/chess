"""Lay a grid of square cells over copper and measure how much of it each touches.

The current between two cells crosses the border they share, so what matters is the
covered part of that border, not whether a cell's centre lies in copper. A straight
track then conducts in proportion to its true width, however it lies on the grid.
"""

import math
from dataclasses import dataclass, replace

import numpy as np
import pcbnew

from .sheet_network import Array, Indices

# Rounding noise, far below any copper that could be made.
_NOTHING = 1e-9
# How many lines across a cell measure its covered area.
_AREA_LINES = 4


@dataclass(frozen=True)
class _Edges:
    """Straight edges in cells. The copper lies on the same side of every one."""

    x: Array
    y: Array
    end_x: Array
    end_y: Array

    def turned(self) -> "_Edges":
        """Swap the axes, which mirrors the shape, and read each edge backwards.

        The two cancel, so that the copper stays on its side.
        """
        return _Edges(self.end_y, self.end_x, self.y, self.x)


@dataclass(frozen=True)
class CopperGrid:
    """Square cells of ``pitch_nm``, counted right and down from a corner."""

    left_nm: int
    top_nm: int
    pitch_nm: int
    rows: int
    columns: int

    @classmethod
    def over(cls, box: pcbnew.BOX2I, pitch_mm: float) -> "CopperGrid":
        """The smallest grid that holds a box."""
        pitch = pcbnew.FromMM(pitch_mm)
        return cls(
            box.GetLeft(),
            box.GetTop(),
            pitch,
            math.ceil((box.GetBottom() - box.GetTop()) / pitch),
            math.ceil((box.GetRight() - box.GetLeft()) / pitch),
        )

    def cell(self, x_nm: float, y_nm: float) -> tuple[int, int]:
        """The row and column of the cell at a position on the grid."""
        row = int((y_nm - self.top_nm) // self.pitch_nm)
        column = int((x_nm - self.left_nm) // self.pitch_nm)
        return min(row, self.rows - 1), min(column, self.columns - 1)

    def across(self, copper: pcbnew.SHAPE_POLY_SET) -> Array:
        """The covered share of the border of each cell and the one to its right."""
        return _covered(self._edges(copper), self.rows, self.columns - 1)

    def down(self, copper: pcbnew.SHAPE_POLY_SET) -> Array:
        """The covered share of the border of each cell and the one below it."""
        return _covered(self._edges(copper).turned(), self.columns, self.rows - 1).T

    def area(self, copper: pcbnew.SHAPE_POLY_SET) -> Array:
        """The covered share of each cell itself."""
        edges = self._edges(copper)
        # Lines through the middle of each quarter of a cell.
        finer = replace(
            edges,
            x=edges.x * _AREA_LINES + 0.5,
            end_x=edges.end_x * _AREA_LINES + 0.5,
        )
        shares = _covered(finer, self.rows, self.columns * _AREA_LINES)
        return shares.reshape(self.rows, self.columns, _AREA_LINES).mean(axis=2)

    def _edges(self, copper: pcbnew.SHAPE_POLY_SET) -> _Edges:
        """All outlines turning one way and all holes the other."""
        empty = np.zeros(0)
        edges = [_Edges(empty, empty, empty, empty)]
        for index in range(copper.OutlineCount()):
            edges.append(self._chain(copper.Outline(index), turn=1))
            edges.extend(
                self._chain(copper.Hole(index, hole), turn=-1)
                for hole in range(copper.HoleCount(index))
            )
        return _Edges(
            np.concatenate([each.x for each in edges]),
            np.concatenate([each.y for each in edges]),
            np.concatenate([each.end_x for each in edges]),
            np.concatenate([each.end_y for each in edges]),
        )

    def _chain(self, chain: pcbnew.SHAPE_LINE_CHAIN, turn: int) -> _Edges:
        """The edges of one closed outline, ``turn`` telling which way round."""
        points = [chain.CPoint(index) for index in range(chain.PointCount())]
        x: Array = np.array([(at.x - self.left_nm) / self.pitch_nm for at in points])
        y: Array = np.array([(at.y - self.top_nm) / self.pitch_nm for at in points])
        end_x, end_y = np.roll(x, -1), np.roll(y, -1)
        doubled_area = float(np.sum(x * end_y)) - float(np.sum(end_x * y))
        if turn * doubled_area > 0:
            return _Edges(x, y, end_x, end_y)
        return _Edges(end_x, end_y, x, y)


def _covered(edges: _Edges, cells: int, lines: int) -> Array:
    """The covered share of the lines x = 1, 2, 3 and so on, one row per cell of y.

    An edge that crosses a line from left to right has the copper at larger y, and
    one from right to left at smaller y. Adding the part of the line beyond every
    crossing, with that sign, leaves the covered part.
    """
    first = _next_line(np.minimum(edges.x, edges.end_x), lines)
    last = _next_line(np.maximum(edges.x, edges.end_x), lines)
    crossings = last - first
    edge = np.repeat(np.arange(len(crossings)), crossings)
    before = np.cumsum(crossings) - crossings
    line = np.arange(len(edge)) - before[edge] + first[edge]
    x, y = edges.x[edge], edges.y[edge]
    run, rise = edges.end_x[edge] - x, edges.end_y[edge] - y
    at = np.clip(y + (line - x) * rise / run, 0, cells)
    row = np.minimum(at.astype(np.intp), cells - 1)
    # Each crossing covers the rest of its own cell and the whole of all later ones.
    steps = np.zeros((cells + 1, lines))
    np.add.at(steps, (row, line - 1), np.sign(run) * (row + 1 - at))
    np.add.at(steps, (row + 1, line - 1), np.sign(run) * (at - row))
    share = np.cumsum(steps, axis=0)[:cells]
    return np.where(share > _NOTHING, np.minimum(share, 1), 0)


def _next_line(x: Array, lines: int) -> Indices:
    """The first line at or beyond a position, or one past the last line."""
    return np.clip(np.ceil(x), 1, lines + 1).astype(np.intp)
