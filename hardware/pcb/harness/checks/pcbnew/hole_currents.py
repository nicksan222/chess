"""Find the current in every plated hole of a supply, and how warm it makes the hole.

The copper is the resistive sheet of `ampacity.py`, which judges the lost voltage. A supply
with several vias side by side can lose little and still push most of its current through the
one that lies nearest. How the current divides depends on the shape of the copper alone, not
on its temperature.
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import chain

import numpy as np
import pcbnew

from pcb.harness import CopperLayer, Endpoint, Net
from pcb.harness.base.pcbnew.render.route import LAYER_IDS

from .copper_grid import CopperGrid
from .hole_walls import (
    WALL_POINTS,
    barrels,
    conducting_layers,
    drill_mm,
    face,
    wall_mm2,
)
from .net_copper import ARC_ERROR_NM, layer_copper, net_pads, place, plated_holes
from .sheet_network import Array, SheetNetwork

_MM_PER_MIL = 0.0254
# IPC-2221, 6.2: amperes = 0.024 x kelvin^0.44 x (square mils)^0.725 for a track inside a
# board. It is a fit to old measurements, taken here for the wall of a hole.
_TRACK_FACTOR, _KELVIN_POWER, _AREA_POWER = 0.024, 0.44, 0.725


@dataclass(frozen=True)
class HoleCurrent:
    """The most current that any part of one plated hole carries."""

    place: str
    drill_mm: float
    amps: float

    @property
    def rise_kelvin(self) -> float:
        """How much warmer than the board the copper of the hole gets."""
        square_mils = wall_mm2(self.drill_mm) / _MM_PER_MIL**2
        amps_at_one_kelvin = _TRACK_FACTOR * math.pow(square_mils, _AREA_POWER)
        return math.pow(self.amps / amps_at_one_kelvin, 1 / _KELVIN_POWER)


def hole_currents(
    board: pcbnew.BOARD,
    net: Net,
    amps: Mapping[Endpoint, float],
    copper_mm: Mapping[CopperLayer, float],
    cell_mm: float,
) -> tuple[HoleCurrent, ...]:
    """Every via and plated pin of a net, for currents that enter it at the given pins.

    A current that leaves is negative, and together they are zero. ``copper_mm`` is the
    thickness of each layer.
    """
    if abs(sum(amps.values())) > 1e-9:
        raise ValueError(f"not all current that enters {net.label} leaves it again")
    pads = _pads(board, net, amps)
    layers = conducting_layers(board, net, chain.from_iterable(pads.values()))
    shapes = [layer_copper(board, net.label, layer) for layer in layers]
    everything = pcbnew.SHAPE_POLY_SET()
    for shape in shapes:
        everything.Append(shape)
    grid = CopperGrid.over(everything.BBox(), cell_mm)
    names = {number: layer for layer, number in LAYER_IDS.items()}
    sheets = [
        (copper_mm[names[layer]], shape)
        for layer, shape in zip(layers, shapes, strict=True)
    ]
    holes = tuple(plated_holes(board, net.label))
    walls = barrels(board, holes, layers, grid)
    network = SheetNetwork(
        np.stack([thickness * grid.across(shape) for thickness, shape in sheets]),
        np.stack([thickness * grid.down(shape) for thickness, shape in sheets]),
        walls,
    )
    into = np.zeros(network.shape)
    for pin, lands in pads.items():
        covered = [(face(land), _covered(land, grid)) for land in lands]
        whole = sum(float(np.sum(area)) for _, area in covered)
        for layer, area in covered:
            into[layers.index(layer)] += amps[pin] * area / whole
    volts = network.voltages(into)
    upper, lower = walls.ends
    flows: Array = walls.siemens * (volts[upper] - volts[lower])
    down: Array = flows.reshape(len(holes), WALL_POINTS, -1).sum(axis=1)
    most: Array = np.abs(down).max(axis=1)
    return tuple(
        HoleCurrent(place(board, hole.GetPosition()), drill_mm(hole), most.item(index))
        for index, hole in enumerate(holes)
    )


def _pads(
    board: pcbnew.BOARD, net: Net, pins: Mapping[Endpoint, float]
) -> dict[Endpoint, list[pcbnew.PAD]]:
    """The lands of each pin. All of them share its current by their size."""
    found: dict[Endpoint, list[pcbnew.PAD]] = {pin: [] for pin in pins}
    for pad in net_pads(board, net.label):
        pin = Endpoint(pad.GetParentFootprint().GetReference(), pad.GetNumber())
        if pin in found:
            found[pin].append(pad)
    if missing := [f"{pin.reference}/{pin.pin}" for pin in pins if not found[pin]]:
        raise ValueError(f"{', '.join(missing)} has no pad on {net.label}")
    return found


def _covered(pad: pcbnew.PAD, grid: CopperGrid) -> Array:
    land = pcbnew.SHAPE_POLY_SET()
    pad.TransformShapeToPolygon(land, face(pad), 0, ARC_ERROR_NM, pcbnew.ERROR_INSIDE)
    return grid.area(land)
