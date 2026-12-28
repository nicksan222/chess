"""Find where the tracks of two nets run side by side on one layer of a finished board.

Such neighbours put noise on each other. Tracks on two layers do not count: a plane beside
every signal layer keeps them apart. Tracks that cross at an angle do not count either,
because they are close to each other for a millimetre at most.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import numpy as np
import pcbnew

from pcb.harness import Net

from .sheet_network import Array

# The sine of the largest angle between tracks that count as parallel: one degree.
_PARALLEL = 0.0175
# Shorter stretches are the corners of tracks that part.
_SHORTEST_MM = 0.05


@dataclass(frozen=True)
class Stretch:
    """Where a track runs beside one of another net, whose width comes second."""

    length_mm: float
    centres_mm: float
    widths_mm: tuple[float, float]


def parallel_tracks(
    board: pcbnew.BOARD, nets: Iterable[Net], reach_mm: float
) -> dict[tuple[str, str], tuple[Stretch, ...]]:
    """All stretches that two of the nets share, by both labels, once in either order.

    ``reach_mm`` is how far apart the middles of two neighbours may lie.
    """
    wanted = {net.label for net in nets}
    layers: dict[int, list[pcbnew.PCB_TRACK]] = defaultdict(list)
    for track in board.GetTracks():
        is_via = isinstance(track, pcbnew.PCB_VIA)
        if track.GetNetname() in wanted and not is_via:
            layers[track.GetLayer()].append(track)
    found: dict[tuple[str, str], list[Stretch]] = defaultdict(list)
    for tracks in layers.values():
        for first, second, stretch in _beside(tracks, reach_mm):
            if first != second:
                found[first, second].append(stretch)
    return {nets: tuple(stretches) for nets, stretches in found.items()}


def _beside(
    tracks: list[pcbnew.PCB_TRACK], reach_mm: float
) -> Iterator[tuple[str, str, Stretch]]:
    """Look from each track at all others, along it and across it."""
    names = [track.GetNetname() for track in tracks]
    widths_mm = [pcbnew.ToMM(track.GetWidth()) for track in tracks]
    corners = [(_place(track.GetStart()), _place(track.GetEnd())) for track in tracks]
    starts: Array = np.array([start for start, _ in corners])
    ways: Array = np.array([end for _, end in corners]) - starts
    lengths: Array = np.hypot(ways[:, 0], ways[:, 1])
    for index, (start, end) in enumerate(corners):
        length = math.dist(start, end)
        along = (end[0] - start[0]) / length, (end[1] - start[1]) / length
        across = -along[1], along[0]
        begin: Array = (starts - start) @ along
        finish: Array = begin + ways @ along
        overlap: Array = np.minimum(np.maximum(begin, finish), length)
        overlap -= np.maximum(np.minimum(begin, finish), 0)
        apart: Array = np.abs((starts + ways / 2 - start) @ across)
        turned: Array = np.abs(ways @ across) / lengths
        close = (turned < _PARALLEL) & (overlap > _SHORTEST_MM) & (apart < reach_mm)
        for other in map(int, np.flatnonzero(close)):
            widths = widths_mm[index], widths_mm[other]
            stretch = Stretch(overlap.item(other), apart.item(other), widths)
            yield names[index], names[other], stretch


def _place(at: pcbnew.VECTOR2I) -> tuple[float, float]:
    return pcbnew.ToMM(at.x), pcbnew.ToMM(at.y)
