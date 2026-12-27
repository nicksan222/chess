"""Reads a print file back and says whether a print service gets a sound solid.

Role: the last look at the file that is sent out. It shares no code with Blender, which
wrote the file, so an error of the exporter cannot hide itself. Coordinates are the plain
numbers of the file, read as millimetres.
"""

from __future__ import annotations

import struct
from collections import Counter
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import cached_property
from itertools import product
from math import floor
from pathlib import Path
from typing import Self, cast

from shared.dimensions.shapes import Point, Span

Corner = tuple[float, float, float]
Triangle = tuple[Corner, Corner, Corner]
Edge = tuple[Corner, Corner]

# What the file may differ from the contract on any axis.
SIZE_TOLERANCE_MM = 0.05

# Binary STL: a header nobody reads, the number of triangles, then for each its normal,
# three corners and two unused bytes.
_HEADER = struct.Struct("<80sI")
_TRIANGLE = struct.Struct("<3f9f2x")
# Edge of the cells that sort the triangles by place.
_CELL_MM = 10.0


@dataclass(frozen=True)
class StlSolid:
    """The surface of one print file; corners with equal coordinates are one corner."""

    triangles: tuple[Triangle, ...]

    @classmethod
    def read(cls, path: Path) -> Self:
        """The triangles of a binary STL file that is complete."""
        content = path.read_bytes()
        count = -1
        if len(content) >= _HEADER.size:
            count = cast(int, _HEADER.unpack_from(content)[1])
        if count < 1 or len(content) != _HEADER.size + count * _TRIANGLE.size:
            raise ValueError(f"{path.name} is no complete binary STL file")
        records = cast(
            Iterator[tuple[float, ...]],
            _TRIANGLE.iter_unpack(content[_HEADER.size :]),
        )
        return cls(
            tuple(
                ((ax, ay, az), (bx, by, bz), (cx, cy, cz))
                for _, _, _, ax, ay, az, bx, by, bz, cx, cy, cz in records
            )
        )

    @cached_property
    def bounds_mm(self) -> tuple[Corner, Corner]:
        """The lowest and the highest coordinate on every axis."""
        (x0, x1), (y0, y1), (z0, z1) = (
            (
                min(corner[axis] for triangle in self.triangles for corner in triangle),
                max(corner[axis] for triangle in self.triangles for corner in triangle),
            )
            for axis in range(3)
        )
        return ((x0, y0, z0), (x1, y1, z1))

    @property
    def size_mm(self) -> Corner:
        (x0, y0, z0), (x1, y1, z1) = self.bounds_mm
        return (x1 - x0, y1 - y0, z1 - z0)

    @cached_property
    def volume_mm3(self) -> float:
        """Below zero when the surface looks inwards."""
        # Measured from a corner of the part, which keeps the terms small.
        x, y, z = self.bounds_mm[0]
        return (
            sum(
                (ax - x) * ((by - y) * (cz - z) - (bz - z) * (cy - y))
                + (ay - y) * ((bz - z) * (cx - x) - (bx - x) * (cz - z))
                + (az - z) * ((bx - x) * (cy - y) - (by - y) * (cx - x))
                for (ax, ay, az), (bx, by, bz), (cx, cy, cz) in self.triangles
            )
            / 6.0
        )

    @cached_property
    def open_edges(self) -> int:
        """Edges that do not join exactly two triangles facing the same way."""
        uses = Counter(edge for triangle in self.triangles for edge in _edges(triangle))
        return sum(uses[a, b] != 1 or uses[b, a] != 1 for a, b in uses)

    @cached_property
    def pieces(self) -> tuple[StlSolid, ...]:
        """Pieces of surface that share no corner: loose bodies and sealed voids."""
        above: dict[Corner, Corner] = {}

        def root(corner: Corner) -> Corner:
            while (higher := above.setdefault(corner, corner)) != corner:
                above[corner] = corner = above[higher]
            return corner

        for a, b, c in self.triangles:
            above[root(b)] = above[root(c)] = root(a)
        pieces: dict[Corner, list[Triangle]] = {}
        for triangle in self.triangles:
            pieces.setdefault(root(triangle[0]), []).append(triangle)
        return tuple(StlSolid(tuple(piece)) for piece in pieces.values())

    def faults(self, size_mm: Corner, shells: int | None = 1) -> tuple[str, ...]:
        """Why this file must not be sent out; empty for a sound solid of that size.

        Without a number of shells it may have any, as long as each is as high as the whole:
        the light skin of a chessboard is one layer of many pieces.
        """
        found: list[str] = []
        if self.open_edges:
            found.append(f"{self.open_edges} open edges")
        if shells is None:
            flat = sum(
                abs(piece.size_mm[2] - self.size_mm[2]) > SIZE_TOLERANCE_MM
                for piece in self.pieces
            )
            if flat:
                found.append(f"{flat} pieces lower than the others")
        elif len(self.pieces) != shells:
            found.append(f"{len(self.pieces)} shells instead of {shells}")
        if self.volume_mm3 <= 0.0:
            found.append("no volume")
        if any(
            abs(measured - wanted) > SIZE_TOLERANCE_MM
            for measured, wanted in zip(self.size_mm, size_mm, strict=True)
        ):
            found.append(f"{_text(self.size_mm)} mm instead of {_text(size_mm)} mm")
        return tuple(found)

    def solid_heights(self, x: float, y: float) -> tuple[Span, ...]:
        """The height ranges that are material at one place, lowest first."""
        crossings = sorted(
            _height_at(triangle, x, y)
            for triangle in self._by_cell.get(_cell(x, y), ())
            if _covers(triangle, x, y)
        )
        return tuple(zip(crossings[::2], crossings[1::2], strict=True))

    def thinnest_mm(self, places: Iterable[Point]) -> float:
        """The least material in one piece over any of the places that has some."""
        return min(
            top - bottom for x, y in places for bottom, top in self.solid_heights(x, y)
        )

    @cached_property
    def _by_cell(self) -> dict[tuple[int, int], list[Triangle]]:
        cells: dict[tuple[int, int], list[Triangle]] = {}
        for triangle in self.triangles:
            xs, ys = [x for x, _, _ in triangle], [y for _, y, _ in triangle]
            left, front = _cell(min(xs), min(ys))
            right, back = _cell(max(xs), max(ys))
            for cell in product(range(left, right + 1), range(front, back + 1)):
                cells.setdefault(cell, []).append(triangle)
        return cells


def _edges(triangle: Triangle) -> tuple[Edge, Edge, Edge]:
    a, b, c = triangle
    return ((a, b), (b, c), (c, a))


def _cell(x: float, y: float) -> tuple[int, int]:
    return (floor(x / _CELL_MM), floor(y / _CELL_MM))


def _covers(triangle: Triangle, x: float, y: float) -> bool:
    """Whether a triangle lies over a place, seen from above.

    Counts the edges to the right of the place. Each edge owns its front end only, so a
    place on the line between two triangles belongs to exactly one of them.
    """
    inside = False
    for (ax, ay, _), (bx, by, _) in _edges(triangle):
        if (ay > y) != (by > y):
            low, high = ((ax, ay), (bx, by)) if ay < by else ((bx, by), (ax, ay))
            along = (y - low[1]) / (high[1] - low[1])
            inside ^= low[0] + along * (high[0] - low[0]) > x
    return inside


def _height_at(triangle: Triangle, x: float, y: float) -> float:
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = triangle
    area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
    along_b = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) / area
    along_c = ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / area
    return az + along_b * (bz - az) + along_c * (cz - az)


def _text(size: Corner) -> str:
    return " x ".join(f"{side:.2f}" for side in size)
