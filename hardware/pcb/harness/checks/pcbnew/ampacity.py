"""Calculate the voltage that a supply rail loses in the copper of a finished board.

The model is a resistive sheet. Each layer is cut into square cells, and two cells
conduct in proportion to the copper on the border between them: fills, tracks and
pads as they are in the board file, with every slot, neck and thermal spoke. Plated
holes join the layers through the wall of the hole alone.

What the model leaves out:

- Two pieces of copper of the same net with a gap narrower than a cell between them
  can count as joined, which makes the drop too small. A track of another net between
  them, with its clearances, makes a gap wider than the default cell. ``plane_gaps``
  rejects the slits that a filled plane can have by itself.
- The layers are taken to be evenly spaced, because a board file may hold no stack.
  This moves only the resistance of the holes, and only a little.
- The copper is as thick as stated and at one temperature. Contacts, solder, fuses
  and switches are no copper of the net and add their own drop.
"""

import math
from collections.abc import Collection, Mapping
from dataclasses import dataclass, replace
from itertools import chain

import numpy as np
import pcbnew

from pcb.harness import CopperLayer, Endpoint, Net
from pcb.harness.base.pcbnew.render.route import LAYER_IDS

from .copper_grid import CopperGrid
from .hole_walls import barrels, conducting_layers, face
from .net_copper import ARC_ERROR_NM, layer_copper, net_pads, plated_holes
from .sheet_network import Array, Indices, SheetNetwork

# Annealed copper at 20 degrees Celsius (IEC 60028), in ohm millimetres, and its
# rise per kelvin.
_RESISTIVITY = 1.7241e-5
_RISE_PER_KELVIN = 3.93e-3

type _Copper = dict[int, pcbnew.SHAPE_POLY_SET]


@dataclass(frozen=True)
class RailModel:
    """The copper of a board, its temperature and how finely to look at it.

    Time and memory grow with the number of cells: half the pitch costs four times
    as much. On a coarser grid the drop comes out slightly too small.
    """

    copper: Mapping[CopperLayer, float]
    temperature_c: float = 60.0
    pitch_mm: float = 0.25

    def __post_init__(self) -> None:
        if not (0 < self.pitch_mm < math.inf and math.isfinite(self.temperature_c)):
            raise ValueError("a rail model needs a positive pitch and a temperature")

    def drop_mv(
        self,
        board: pcbnew.BOARD,
        net: Net,
        source: Endpoint,
        loads: Mapping[Endpoint, float],
        at: Collection[Endpoint] = (),
    ) -> float:
        """The largest drop from the source pad to any pad in ``at``, in millivolts.

        Without ``at`` it is the drop to any load pad. A pad that draws nothing shows
        what the loads take off its voltage. Current spreads evenly over a pad. That of a through-hole pin enters on the
        face where its part sits, which charges the wall of the hole to the drop.
        """
        if not loads or not all(0 < amperes < math.inf for amperes in loads.values()):
            raise ValueError("a rail needs at least one load, each with a real current")
        ends = {each: _pads(board, net, each) for each in (source, *loads, *at)}
        layers = conducting_layers(board, net, chain.from_iterable(ends.values()))
        siemens = self._sheet_siemens(layers)
        shapes = {layer: layer_copper(board, net.label, layer) for layer in layers}
        _require_path(board, net, shapes, ends, source)
        everything = pcbnew.SHAPE_POLY_SET()
        for shape in shapes.values():
            everything.Append(shape)
        grid = CopperGrid.over(everything.BBox(), self.pitch_mm)
        walls = barrels(board, tuple(plated_holes(board, net.label)), layers, grid)
        network = SheetNetwork(
            np.stack([siemens[layer] * grid.across(shapes[layer]) for layer in layers]),
            np.stack([siemens[layer] * grid.down(shapes[layer]) for layer in layers]),
            replace(walls, siemens=walls.siemens / self._resistivity),
        )
        contacts = {end: _contact(pads, layers, grid) for end, pads in ends.items()}
        currents = np.zeros(math.prod(network.shape))
        for end, amperes in ((source, -sum(loads.values())), *loads.items()):
            currents[contacts[end].cells] -= amperes * contacts[end].shares
        voltages = network.voltages(currents.reshape(network.shape)).ravel()
        level = {
            end: float(np.sum(voltages[contact.cells] * contact.shares))
            for end, contact in contacts.items()
        }
        return 1000 * max(level[source] - level[end] for end in at or loads)

    @property
    def _resistivity(self) -> float:
        """Ohm millimetres at the board's temperature."""
        return _RESISTIVITY * (1 + _RISE_PER_KELVIN * (self.temperature_c - 20))

    def _sheet_siemens(self, layers: list[int]) -> dict[int, float]:
        """What a square of each layer conducts, whatever its size."""
        known = {
            LAYER_IDS[layer]: thickness for layer, thickness in self.copper.items()
        }
        names = {number: layer for layer, number in LAYER_IDS.items()}
        for layer in layers:
            if not 0 < known.get(layer, 0) < math.inf:
                raise ValueError(
                    f"the rail uses {names[layer]}: give its copper thickness"
                )
        return {layer: known[layer] / self._resistivity for layer in layers}


@dataclass(frozen=True)
class _Contact:
    """The cells under a pin's lands, by their number in the whole network.

    ``shares`` says how much of the pin's current enters each; together they are one.
    """

    cells: Indices
    shares: Array


def _pads(board: pcbnew.BOARD, net: Net, end: Endpoint) -> list[pcbnew.PAD]:
    """The land with the pin's number, which must be on the net.

    A further land of the pin has a number of its own, such as ``1b``. It feeds
    nothing here, so the drop errs towards too large.
    """
    pads = [
        pad
        for pad in net_pads(board, net.label)
        if pad.GetNumber() == end.pin
        and pad.GetParentFootprint().GetReference() == end.reference
    ]
    if not pads:
        raise ValueError(f"{end.reference}/{end.pin} has no pad on {net.label}")
    return pads


def _require_path(
    board: pcbnew.BOARD,
    net: Net,
    shapes: _Copper,
    ends: Mapping[Endpoint, list[pcbnew.PAD]],
    source: Endpoint,
) -> None:
    """Name every load that no copper of the net joins to the source."""
    joints = [
        _pieces_at(shapes, hole.GetPosition())
        for hole in plated_holes(board, net.label)
    ]
    touched = {
        end: {
            piece
            for pad in pads
            for piece in _pieces_at({face(pad): shapes[face(pad)]}, pad.GetPosition())
        }
        for end, pads in ends.items()
    }
    fed = set(touched[source])
    while grown := [joint for joint in joints if joint & fed and not joint <= fed]:
        fed.update(*grown)
    lost = [f"{end.reference}/{end.pin}" for end in ends if not touched[end] & fed]
    if lost:
        raise ValueError(
            f"no {net.label} copper joins {source.reference}/{source.pin} "
            f"to {', '.join(lost)}"
        )


def _pieces_at(shapes: _Copper, at: pcbnew.VECTOR2I) -> set[tuple[int, int]]:
    """The separate pieces of copper, by layer and number, at one position."""
    return {
        (layer, index)
        for layer, shape in shapes.items()
        for index in range(shape.OutlineCount())
        if shape.Contains(at, index)
    }


def _contact(pads: list[pcbnew.PAD], layers: list[int], grid: CopperGrid) -> _Contact:
    """Spread a pin's current evenly over the area of its lands."""
    covered = np.zeros((len(layers), grid.rows, grid.columns))
    for pad in pads:
        land = pcbnew.SHAPE_POLY_SET()
        pad.TransformShapeToPolygon(
            land, face(pad), 0, ARC_ERROR_NM, pcbnew.ERROR_INSIDE
        )
        covered[layers.index(face(pad))] += grid.area(land)
    cells = np.flatnonzero(covered)
    shares = covered.ravel()[cells]
    return _Contact(cells, shares / float(np.sum(shares)))
