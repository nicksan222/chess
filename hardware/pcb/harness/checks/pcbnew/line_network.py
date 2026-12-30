"""Follow an edge through a network of coupled lines, resistors and capacitors.

`coupled_lines.py` does so for one quiet line and one neighbour. Here any number of points can
be joined in any way, such as the wires of a ribbon with the tracks in front of them and the
inputs behind them. ngspice gives up on that many coupled coils.

Every line is cut into short sections: coils, with half of the capacitance of a section at each
of their ends. The trapezoidal rule takes all voltages from one step to the next. It neither
adds nor takes energy, so what rings in the network rings here too.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from .sheet_network import Array

GROUND = "0"


@dataclass(frozen=True)
class _Coils:
    """The coupled coils of one section, by the numbers of the points at their ends."""

    ends: tuple[tuple[int, int], ...]
    henries: Array


class LineNetwork:
    """Points with names, and what joins them. ``GROUND`` is always there."""

    def __init__(self) -> None:
        self._points: dict[str, int] = {GROUND: -1}
        self._siemens: list[tuple[int, int, float]] = []
        self._farads: list[tuple[int, int, float]] = []
        self._coils: list[_Coils] = []
        self._outputs: list[tuple[int, float]] = []

    def resistor(self, one: str, other: str, ohms: float) -> None:
        self._siemens.append((self._at(one), self._at(other), 1 / ohms))

    def capacitor(self, one: str, other: str, farads: float) -> None:
        self._farads.append((self._at(one), self._at(other), farads))

    def output(self, at: str, ohms: float) -> None:
        """Something that drives this point from behind its own resistance."""
        self.resistor(at, GROUND, ohms)
        self._outputs.append((self._at(at), 1 / ohms))

    def lines(
        self,
        starts: Sequence[str],
        ends: Sequence[str],
        henries: Array,
        farads: Array,
        sections: int,
    ) -> None:
        """Lines that run side by side, with what they have over their whole length.

        ``farads`` is Maxwell's matrix: its rows add up to the capacitance to ground.
        """
        number = len(self._coils)
        between = (
            [f"{start} {number}.{section}" for start in starts]
            for section in range(1, sections)
        )
        along = [starts, *between, ends]
        for section, points in enumerate(along):
            part = (0.5 if section in (0, sections) else 1.0) / sections
            self._share_capacitance(points, farads * part)
        for before, after in pairwise(along):
            joints = zip(before, after, strict=True)
            self._coils.append(
                _Coils(
                    tuple((self._at(one), self._at(other)) for one, other in joints),
                    henries / sections,
                )
            )

    def edges(
        self,
        edge_seconds: float,
        end_seconds: float,
        step_seconds: float,
        watched: Sequence[str],
    ) -> Array:
        """What each output does alone when it rises from 0 to 1 V, by time, point and output.

        The network is linear. So all other waves are sums of these: of edges in the other
        direction, of other heights, at other times and at several outputs.
        """
        siemens, farads = self._matrix(self._siemens), self._matrix(self._farads)
        coils = self._coil_matrix()
        push = np.zeros((len(self._points) - 1, len(self._outputs)))
        for column, (point, output_siemens) in enumerate(self._outputs):
            push[point, column] = output_siemens

        slow = siemens / 2 + coils * step_seconds / 4
        gain = np.linalg.inv(farads / step_seconds + slow)
        keep: Array = gain @ (farads / step_seconds - slow)
        push = gain @ push

        steps = round(end_seconds / step_seconds) + 1
        heights = [
            min(step * step_seconds / edge_seconds, 1.0) for step in range(steps)
        ]
        rows = [self._at(point) for point in watched]
        volts = np.zeros_like(push)
        through_coils = np.zeros_like(push)
        seen = np.zeros((steps, len(rows), len(self._outputs)))
        for step, (before, after) in enumerate(pairwise(heights), start=1):
            volts_after: Array = (
                keep @ volts - gain @ through_coils + push * (before + after) / 2
            )
            through_coils += coils @ (volts + volts_after) * step_seconds / 2
            volts = volts_after
            seen[step] = volts[rows]
        return seen

    def _at(self, point: str) -> int:
        return self._points.setdefault(point, len(self._points) - 1)

    def _share_capacitance(self, points: Sequence[str], farads: Array) -> None:
        to_ground: Array = farads.sum(axis=1)
        for row, point in enumerate(points):
            self.capacitor(point, GROUND, to_ground.item(row))
            for column in range(row):
                self.capacitor(point, points[column], -farads.item(row, column))

    def _matrix(self, joints: Sequence[tuple[int, int, float]]) -> Array:
        """What flows out of every point, for one volt at every other one."""
        size = len(self._points) - 1
        matrix = np.zeros((size, size))
        for one, other, value in joints:
            for point, far in ((one, other), (other, one)):
                if point >= 0:
                    matrix[point, point] += value
                    if far >= 0:
                        matrix[point, far] -= value
        return matrix

    def _coil_matrix(self) -> Array:
        """How fast the currents out of every point grow with the voltages."""
        size = len(self._points) - 1
        matrix = np.zeros((size, size))
        for coils in self._coils:
            across = np.zeros((len(coils.ends), size))
            for row, (one, other) in enumerate(coils.ends):
                for point, sign in ((one, 1.0), (other, -1.0)):
                    if point >= 0:
                        across[row, point] = sign
            matrix += across.T @ np.linalg.inv(coils.henries) @ across
        return matrix
