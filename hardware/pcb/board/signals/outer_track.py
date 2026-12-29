"""Capacitance and inductance of one track on an outer face, in the stack of this board.

The usual formulas take a track for a thin, bare sheet. Its real thickness and the solder mask
over it lower its impedance: here by 15 % at 0.127 mm and by 9 % at 0.31 mm.

So the cross-section is cut into small cells: the ground plane, the prepreg, the track, the mask
over both and the air above. The electric field spreads through them as a current spreads through
sheets of metal, and permittivity takes the place of conductance. `sheet_network.py` solves that.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from itertools import pairwise
from math import ceil, sqrt

import numpy as np

from pcb.harness.checks.pcbnew.sheet_network import Array, SheetNetwork

from ..stackup import LAYER_COPPER_MM, OUTER_DIELECTRIC, SOLDER_MASK

# Lowest and highest impedance of a real track, as a part of the calculated one. Assumed: 15 %
# either way, because the board is ordered without controlled impedance. PCBWay lets the width
# of a track vary by 20 %, which alone moves the impedance by 7 to 13 %.
IMPEDANCES = (0.85, 1.15)

_VACUUM_PF_PER_MM = 8.8541878128e-3
_LIGHT_MM_PER_NS = 299.792458
# Half of this moves the impedance by 0.3 %.
_CELL_MM = 0.006
# How much air is counted above and beside the track. Twice as much moves it by 0.7 %.
_AIR_MM = 1.0
# So much more than any permittivity that all of the metal has one voltage.
_METAL = 1e6


@dataclass(frozen=True)
class OuterTrack:
    """What a track has per millimetre."""

    picofarads: float
    nanohenries: float

    @property
    def ohms(self) -> float:
        return sqrt(1000 * self.nanohenries / self.picofarads)

    @property
    def seconds(self) -> float:
        """How long an edge takes for a millimetre."""
        return sqrt(self.nanohenries * self.picofarads * 1e-21)


@cache
def outer_track(width_mm: float) -> OuterTrack:
    """A track that is alone, one sheet of prepreg away from its ground plane."""
    in_air = _picofarads(width_mm, prepreg=1.0, mask=1.0)
    return OuterTrack(
        _picofarads(
            width_mm, prepreg=OUTER_DIELECTRIC.epsilon_r, mask=SOLDER_MASK.epsilon_r
        ),
        # In air a wave travels at the speed of light. The factor turns ns2 / pF into nH.
        1000 / (_LIGHT_MM_PER_NS**2 * in_air),
    )


def _picofarads(width_mm: float, *, prepreg: float, mask: float) -> float:
    """Between the track and its plane, per millimetre, for two permittivities."""
    side = width_mm / 2
    bottom = OUTER_DIELECTRIC.height_mm
    top = bottom + LAYER_COPPER_MM
    mask_mm = SOLDER_MASK.height_mm
    # Only one half is needed, because the other one is its mirror image.
    x, width = _cells(0, side, side + mask_mm, side + _AIR_MM)
    y, height = _cells(
        -_CELL_MM, 0, bottom, bottom + mask_mm, top, top + mask_mm, top + _AIR_MM
    )
    y = y[:, None]
    height = height[:, None]

    material = np.ones((y.size, x.size))
    material[(y > bottom) & (y < bottom + mask_mm) & (x > 0)] = mask
    material[(y > bottom) & (y < top + mask_mm) & (x < side + mask_mm)] = mask
    material[(y < bottom) & (x > 0)] = prepreg
    track = (y > bottom) & (y < top) & (x < side)
    plane = (y < 0) & (x > 0)
    material[track | plane] = _METAL

    # From the middle of one cell to the middle of the next one.
    half_across = width / 2 / (material * height)
    half_up = height / 2 / (material * width)
    across = 1 / (half_across[:, 1:] + half_across[:, :-1])
    up = 1 / (half_up[1:] + half_up[:-1])

    # One ampere enters the track and leaves the plane. Each has the same voltage everywhere.
    flow = track / np.sum(track) - plane / np.sum(plane)
    volts = SheetNetwork(across[None], up[None]).voltages(flow[None])
    difference = float(np.sum(volts * flow))
    return 2 * _VACUUM_PF_PER_MM / difference


def _cells(*borders: float) -> tuple[Array, Array]:
    """The middle and the size of every cell. Each border falls between two cells."""
    edges = [
        np.linspace(start, end, ceil((end - start) / _CELL_MM), endpoint=False)
        for start, end in pairwise(borders)
    ]
    line = np.array([*np.concatenate(edges), borders[-1]])
    return (line[1:] + line[:-1]) / 2, np.diff(line)
