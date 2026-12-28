"""Add up the noise that the neighbours of each line put on it.

A neighbour is every track that runs beside the line on the same face, up to 2 mm away.
Each one is simulated alone, with its strongest output and its fastest edge, while the
weakest output holds the quiet line. `noise_limits.py` tells which these are.

The model takes the worst of what it does not know:

- All stretches that two lines run side by side count as one straight stretch, with nothing
  between them. A branch would only take some of the noise away.
- The pins at the ends have any capacitance from a bare input of the Pi to that of the
  screen module with its connector.
- All neighbours switch in the moment in which their noise adds up.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from functools import cache

import numpy as np
import pcbnew

from pcb.harness.checks.pcbnew.coupled_lines import NoisyPair, noise
from pcb.harness.checks.pcbnew.coupled_tracks import (
    CoupledTracks,
    Matrix,
    coupled_tracks,
)
from pcb.harness.checks.pcbnew.parallel_tracks import Stretch, parallel_tracks
from pcb.harness.checks.pcbnew.sheet_network import Array

from ..nets import BoardNet
from ..stackup import OUTER_DIELECTRIC
from .clock_edges import PI_OUTPUT
from .noise_limits import SETTINGS, SIGNALS, STILL_WHILE_READ, Level

# All that lies further away, up to 5 mm, adds a twentieth to the largest sums.
REACH_MM = 2.0
PINS_PF = (5.0, 10.0, 15.0)
EDGE_NS = PI_OUTPUT.edge_seconds[0] * 1e9
# By then the longest line of the board has carried its noise there and back three times.
END_NS = 40.0

type Neighbours = Mapping[tuple[str, str], tuple[Stretch, ...]]


@dataclass(frozen=True)
class LineNoise:
    """What the neighbours of one line do to one of its levels.

    ``waves`` holds the worst voltage of each neighbour, step by step after its edge.
    """

    net: BoardNet
    level: Level
    step_ns: float
    waves: Mapping[BoardNet, Array]

    @property
    def volts(self) -> float:
        return sum(wave.max().item() for wave in self.waves.values())

    def quiet_after_ns(self, volts: float) -> float:
        """When noise that starts everywhere at once last goes beyond ``volts``."""
        beyond = np.flatnonzero(sum(self.waves.values()) > volts)
        return (beyond.max().item() + 1) * self.step_ns if beyond.size else 0.0


def neighbours(board: pcbnew.BOARD) -> Neighbours:
    """Where the lines and the setting nets of the board run side by side."""
    return parallel_tracks(board, (*SIGNALS, *SETTINGS), REACH_MM)


def line_noise(beside: Neighbours, nets: Iterable[BoardNet]) -> tuple[LineNoise, ...]:
    """The noise on every level of the given lines, if they have a neighbour at all."""
    cases = list(_cases(beside, frozenset(nets)))
    places = {pair: index for index, pair in enumerate({case.pair for case in cases})}
    found = noise(tuple(places), edge_ns=EDGE_NS, end_ns=END_NS)
    waves: dict[tuple[BoardNet, Level], dict[BoardNet, Array]] = defaultdict(dict)
    for case in cases:
        seen: Array = found.volts[:, places[case.pair]] * SIGNALS[case.neighbour].volts
        # A falling neighbour does the opposite of a rising one.
        harm = [
            seen * edge.value * case.level.towards.value
            for edge in SIGNALS[case.neighbour].edges
        ]
        wave = waves[case.net, case.level]
        worst: Array = np.max(harm, axis=(0, 2))
        wave[case.neighbour] = np.maximum(wave.get(case.neighbour, 0), worst)
    return tuple(
        LineNoise(net, level, found.step_ns, by_neighbour)
        for (net, level), by_neighbour in waves.items()
    )


@dataclass(frozen=True)
class _Case:
    """One neighbour that switches at one of its ends."""

    net: BoardNet
    level: Level
    neighbour: BoardNet
    pair: NoisyPair


def _cases(beside: Neighbours, nets: frozenset[BoardNet]) -> Iterator[_Case]:
    for (label, other), stretches in beside.items():
        net, neighbour = BoardNet(label), BoardNet(other)
        still = *SETTINGS, *STILL_WHILE_READ.get(net, ())
        if net not in nets or neighbour in still:
            continue
        moving = SIGNALS[neighbour]
        length_mm = round(sum(stretch.length_mm for stretch in stretches), 1)
        tracks = _mean_tracks(stretches)
        for level in SIGNALS[net].levels:
            for end in moving.driven_at if moving.edges else ():
                for pin_pf in PINS_PF:
                    pair = NoisyPair(
                        tracks,
                        length_mm,
                        held_ohms=level.ohms,
                        driver_ohms=moving.strongest_ohms,
                        same_end=end is level.held_at,
                        pin_pf=pin_pf,
                    )
                    yield _Case(net, level, neighbour, pair)


def _mean_tracks(stretches: tuple[Stretch, ...]) -> CoupledTracks:
    """What two lines share per millimetre, over all stretches that they run together."""
    solved = [
        _solved_tracks(round(stretch.centres_mm, 2), stretch.widths_mm)
        for stretch in stretches
    ]
    lengths = [stretch.length_mm for stretch in stretches]

    def mean(matrices: Iterable[Matrix]) -> Matrix:
        rows: Array = np.average(tuple(matrices), axis=0, weights=lengths)
        return ((rows.item(0), rows.item(1)), (rows.item(2), rows.item(3)))

    return CoupledTracks(
        mean(tracks.picofarads for tracks in solved),
        mean(tracks.nanohenries for tracks in solved),
    )


@cache
def _solved_tracks(centres_mm: float, widths_mm: tuple[float, float]) -> CoupledTracks:
    return coupled_tracks((0, centres_mm), widths_mm, OUTER_DIELECTRIC)
