"""Capacitance and inductance of parallel tracks on an outer face over a plane.

Every track is cut into strips, and the charge on them is found that puts each track on
one voltage (method of moments). The plane and the surface of the board act on the field
like mirrors, so each strip also has a row of image charges below it (Silvester, 1968).
The inductance follows from the capacitance without the board, because a wave in air
travels at the speed of light.

The tracks are taken as thin and bare. Their real thickness and the solder mask bring
neighbours a little closer than this model says.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import cast

import numpy as np

from pcb.harness.base.pcbnew.stackup import Dielectric

from .sheet_network import Array

_VACUUM_PF_PER_MM = 8.8541878128e-3
_LIGHT_MM_PER_NS = 299.792458
# Strips per track, narrow at its edges, where the charge crowds.
_STRIPS = 16
# How many image charges count. Each is weaker than the last by (e - 1) / (e + 1).
_IMAGES = 40

# One row and one column per track.
type Matrix = tuple[tuple[float, ...], ...]


@dataclass(frozen=True)
class CoupledTracks:
    """What each track has of its own and in common with the others, per millimetre.

    The capacitances between two different tracks are negative, as in Maxwell's matrix:
    the diagonal holds all capacitance of a track, to the plane and to its neighbours.
    """

    picofarads: Matrix
    nanohenries: Matrix


def coupled_tracks(
    centres_mm: Sequence[float], widths_mm: Sequence[float], dielectric: Dielectric
) -> CoupledTracks:
    """Tracks that lie side by side at ``centres_mm`` across their direction."""
    in_air = _capacitance(centres_mm, widths_mm, replace(dielectric, epsilon_r=1.0))
    return CoupledTracks(
        picofarads=_plain(_capacitance(centres_mm, widths_mm, dielectric)),
        # The factor turns ns2 / (pF mm) into nH / mm.
        nanohenries=_plain(1000 * np.linalg.inv(in_air) / _LIGHT_MM_PER_NS**2),
    )


def _plain(matrix: Array) -> Matrix:
    rows = cast("list[list[float]]", matrix.tolist())
    return tuple(tuple(row) for row in rows)


def _capacitance(
    centres_mm: Sequence[float], widths_mm: Sequence[float], dielectric: Dielectric
) -> Array:
    edges = -np.cos(np.linspace(0, math.pi, _STRIPS + 1)) / 2
    borders = np.array(centres_mm)[:, None] + np.outer(widths_mm, edges)
    middle = ((borders[:, 1:] + borders[:, :-1]) / 2).ravel()
    width = np.diff(borders).ravel()
    volts = _volts(middle[:, None] - middle, width, dielectric)
    # One column for each track at 1 V while all others are at 0 V.
    held = np.repeat(np.eye(len(centres_mm)), _STRIPS, axis=0)
    charges: Array = np.linalg.solve(volts, held)
    return charges.reshape(len(centres_mm), _STRIPS, -1).sum(axis=1)


def _volts(distance: Array, width: Array, dielectric: Dielectric) -> Array:
    """The voltage in the middle of every strip (row) for 1 pC/mm on another (column)."""
    epsilon = dielectric.epsilon_r
    mirror = -(epsilon - 1) / (epsilon + 1)
    images = sum(
        mirror ** (image - 1)
        * np.log(np.hypot(distance, 2 * image * dielectric.height_mm))
        for image in range(1, _IMAGES + 1)
    )
    volts = (1 - mirror) * images - _mean_logarithm(distance, width)
    return np.asarray(volts) / (math.pi * _VACUUM_PF_PER_MM * (epsilon + 1))


def _mean_logarithm(distance: Array, width: Array) -> Array:
    """The mean of ln|x| over a strip. It stays finite on the strip itself."""
    left, right = distance - width / 2, distance + width / 2
    return (right * np.log(np.abs(right)) - left * np.log(np.abs(left))) / width - 1
