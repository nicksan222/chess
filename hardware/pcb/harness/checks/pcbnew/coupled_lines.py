"""Simulate the noise that a switching line puts on a quiet one beside it.

Both lines are cut into short sections with the capacitance and inductance that
`coupled_tracks.py` finds. Currents and voltages then take turns, half a step apart
(finite differences in time; Paul, Analysis of Multiconductor Transmission Lines). Many
pairs are simulated at once, which takes little longer than one.

The lines are without losses. A resistor drives or holds each of them at one end.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from math import ceil, sqrt

import numpy as np

from .coupled_tracks import CoupledTracks
from .sheet_network import Array

# A tenth of what an edge of 1 ns covers on a track. Shorter lines count as this long.
_SECTION_MM = 10.0


@dataclass(frozen=True)
class NoisyPair:
    """A quiet line and a neighbour that switches by one volt.

    In ``tracks`` the quiet line comes first. ``held_ohms`` holds it at one end, and
    ``driver_ohms`` drives the neighbour at the same end or at the other one. Both lines
    have a pin of ``pin_pf`` at both ends.
    """

    tracks: CoupledTracks
    length_mm: float
    held_ohms: float
    driver_ohms: float
    same_end: bool
    pin_pf: float

    @property
    def sections(self) -> int:
        return max(1, int(self.length_mm / _SECTION_MM))

    @property
    def section_mm(self) -> float:
        return max(self.length_mm / self.sections, _SECTION_MM)

    @property
    def farads(self) -> Array:
        """The capacitance of one section in nanofarads, which fit volts and nanoseconds."""
        return np.array(self.tracks.picofarads) * self.section_mm / 1000

    @property
    def henries(self) -> Array:
        """The inductance of one section in nanohenries."""
        return np.array(self.tracks.nanohenries) * self.section_mm

    @property
    def longest_step_ns(self) -> float:
        """Within one step no wave may cross a whole section."""
        squares: Array = np.linalg.eigvals(self.henries @ self.farads).real
        return sqrt(squares.min().item())


@dataclass(frozen=True)
class Noise:
    """What each quiet line sees, by step in time, pair, and end of the line.

    The end that is held comes first.
    """

    step_ns: float
    volts: Array


def noise(pairs: Sequence[NoisyPair], *, edge_ns: float, end_ns: float) -> Noise:
    """All neighbours start to switch at once and take ``edge_ns``."""
    step_ns = 0.9 * min(pair.longest_step_ns for pair in pairs)
    longest = max(pair.sections for pair in pairs)
    # By pair and place along the line, and then for the quiet line and its neighbour.
    shape = (len(pairs), longest + 1, 2)
    push = np.zeros((*shape, 2))
    farads = np.tile(np.eye(2), (len(pairs), longest + 1, 1, 1))
    siemens, feed = np.zeros(shape), np.zeros(shape)
    for row, pair in enumerate(pairs):
        last = pair.sections
        push[row, :last] = step_ns * np.linalg.inv(pair.henries)
        farads[row, : last + 1] = pair.farads
        farads[row, [0, last]] = pair.farads / 2 + np.eye(2) * pair.pin_pf / 1000
        driven = 0 if pair.same_end else last
        siemens[row, 0, 0] = 1 / pair.held_ohms
        siemens[row, driven, 1] = feed[row, driven, 1] = 1 / pair.driver_ohms
    leak = siemens[..., None] * np.eye(2) / 2
    gain = np.linalg.inv(farads / step_ns + leak)
    keep = gain @ (farads / step_ns - leak)
    volts, amps = np.zeros(shape), np.zeros(shape)
    rows, ends = range(len(pairs)), [pair.sections for pair in pairs]
    seen: list[Array] = []
    for step in range(ceil(end_ns / step_ns)):
        driver_volts = min((step + 0.5) * step_ns / edge_ns, 1)
        amps[:, :-1] += _times(push[:, :-1], volts[:, :-1] - volts[:, 1:])
        into = feed * driver_volts - amps
        into[:, 1:] += amps[:, :-1]
        volts = _times(keep, volts) + _times(gain, into)
        seen.append(np.stack((volts[:, 0, 0], volts[rows, ends, 0]), axis=1))
    return Noise(step_ns, np.stack(seen))


def _times(matrices: Array, vectors: Array) -> Array:
    """Every 2 by 2 matrix times its vector, three times as fast as `np.matmul` does it."""
    return matrices[..., 0] * vectors[..., :1] + matrices[..., 1] * vectors[..., 1:]
