"""Find the voltages in flat copper of any shape, on several layers.

Each layer is cut into square cells, and neighbouring cells are joined by a
conductance. Plated holes join the cells of two layers. Kirchhoff's current law in
every cell then gives one linear equation per cell, a few hundred thousand for a
plane. Conjugate gradients solve them; a coarser copy of the same network, itself
helped by a coarser one, carries the slow part of each correction across the board,
so that a few dozen steps are enough.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np
import numpy.typing as npt

type Array = npt.NDArray[np.float64]
type Indices = npt.NDArray[np.intp]

# Up to this many cells the equations are solved directly.
_SMALL = 64
# The share of a cell's own correction that one smoothing step applies.
_DAMPING = 0.7
_TOLERANCE = 1e-5
_MOST_STEPS = 200


@dataclass(frozen=True)
class Barrels:
    """Plated holes. Entry ``k`` of every array describes the same one.

    Each joins the cell at ``row`` and ``column`` of the ``upper`` layer to the
    cell right below it on the ``lower`` layer.
    """

    upper: Indices
    lower: Indices
    row: Indices
    column: Indices
    siemens: Array

    @property
    def ends(self) -> tuple[tuple[Indices, Indices, Indices], ...]:
        """The cells at the upper and at the lower ends."""
        return tuple((end, self.row, self.column) for end in (self.upper, self.lower))


class SheetNetwork:
    """Copper cells on ``layers`` of ``rows`` by ``columns``, and what joins them.

    ``across[layer, row, column]`` joins a cell to the one on its right and
    ``down[layer, row, column]`` to the one below it, both in siemens.
    """

    def __init__(
        self, across: Array, down: Array, barrels: Barrels | None = None
    ) -> None:
        self._across, self._down, self._barrels = across, down, barrels
        self.shape: tuple[int, int, int] = (*across.shape[:2], down.shape[2])
        self._share = self._damped_inverse()
        small = math.prod(self.shape) <= _SMALL
        self._direct = self._inverse() if small else None
        self._coarse = None if small else self._coarser()

    def voltages(self, currents: Array) -> Array:
        """The voltage in each cell for the current that flows into it.

        The currents must add up to zero, and copper must join the cells that
        they enter and leave. Only differences between the voltages mean anything.
        """
        voltages = np.zeros(self.shape)
        rest = currents.copy()
        correction = self._correct(rest)
        direction = correction.copy()
        size = first = _dot(rest, correction)
        for _ in range(_MOST_STEPS):
            if size <= _TOLERANCE**2 * first:
                return voltages
            flow = self.outflow(direction)
            loss = _dot(direction, flow)
            if loss <= 0:
                break  # The currents ask for a voltage between separate parts.
            step = size / loss
            voltages += step * direction
            flow *= step
            rest -= flow
            correction = self._correct(rest)
            previous, size = size, _dot(rest, correction)
            direction *= size / previous
            direction += correction
        raise ArithmeticError("copper network did not settle")

    def outflow(self, voltages: Array) -> Array:
        """The current that leaves each cell towards its neighbours."""
        right = voltages[:, :, :-1] - voltages[:, :, 1:]
        right *= self._across
        below = voltages[:, :-1] - voltages[:, 1:]
        below *= self._down
        flow = np.zeros(self.shape)
        flow[:, :, :-1] += right
        flow[:, :, 1:] -= right
        flow[:, :-1] += below
        flow[:, 1:] -= below
        if self._barrels is not None:
            upper, lower = self._barrels.ends
            current = self._barrels.siemens * (voltages[upper] - voltages[lower])
            np.add.at(flow, upper, current)
            np.add.at(flow, lower, -current)
        return flow

    def _damped_inverse(self) -> Array:
        """The damped inverse of each cell's own conductance; zero without copper."""
        total = np.zeros(self.shape)
        total[:, :, :-1] += self._across
        total[:, :, 1:] += self._across
        total[:, :-1] += self._down
        total[:, 1:] += self._down
        if self._barrels is not None:
            for end in self._barrels.ends:
                np.add.at(total, end, self._barrels.siemens)
        copper = total > 0
        total[~copper] = 1.0
        return np.where(copper, _DAMPING / total, 0.0)

    def _inverse(self) -> Array:
        """The full equations, solved once for every cell of a small network."""
        cells = np.eye(math.prod(self.shape)).reshape(-1, *self.shape)
        rows = np.stack([self.outflow(cell).ravel() for cell in cells])
        # Voltages that push no current are not in the equations; leave them out.
        return np.linalg.pinv(rows, rcond=1e-10, hermitian=True)

    def _coarser(self) -> SheetNetwork:
        """The same copper with two by two cells joined into one.

        Two borders side by side conduct twice as well, over twice the distance;
        with half of their sum the larger cells drop the same voltage.
        """
        _, rows, columns = self.shape
        odd = ((0, 0), (0, rows % 2), (0, columns % 2))
        across = np.pad(self._across, odd)[:, :, 1::2]
        down = np.pad(self._down, odd)[:, 1::2]
        barrels = self._barrels
        if barrels is not None:
            barrels = replace(barrels, row=barrels.row // 2, column=barrels.column // 2)
        return SheetNetwork(
            (across[:, 0::2] + across[:, 1::2]) / 2,
            (down[:, :, 0::2] + down[:, :, 1::2]) / 2,
            barrels,
        )

    def _correct(self, rest: Array) -> Array:
        """Roughly the voltages that would drive the given currents."""
        if self._direct is not None:
            return (self._direct @ rest.ravel()).reshape(self.shape)
        assert self._coarse is not None
        voltages = self._share * rest
        left = rest - self.outflow(voltages)
        _, rows, columns = self.shape
        left = np.pad(left, ((0, 0), (0, rows % 2), (0, columns % 2)))
        blocks = left[:, 0::2] + left[:, 1::2]
        wide = self._coarse._correct(blocks[:, :, 0::2] + blocks[:, :, 1::2])
        fine = np.repeat(np.repeat(wide, 2, axis=1), 2, axis=2)
        voltages += fine[:, :rows, :columns]
        left = rest - self.outflow(voltages)
        left *= self._share
        voltages += left
        return voltages


def _dot(first: Array, second: Array) -> float:
    # A BLAS dot product would start threads that wait for each other on a busy
    # machine; a plain sum is as fast here.
    return float(np.sum(first * second))
