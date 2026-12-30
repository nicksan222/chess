"""Solve the few resistors that hold one line, over every end of their tolerances."""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from functools import cache
from itertools import product

import numpy as np
import numpy.typing as npt

from .pins import Range

type Array = npt.NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class Branch:
    """A resistor from a node to a fixed voltage."""

    node: int
    volts: float
    ohms: Range


@dataclass(frozen=True, slots=True)
class Link:
    """A resistor between two nodes."""

    first: int
    second: int
    ohms: Range


@dataclass(frozen=True, slots=True)
class Transistor:
    """An N-channel MOSFET between two nodes, and the voltage of its gate."""

    source: int
    drain: int
    gate_volts: float
    threshold_volts: float
    ohms: Range


@dataclass(frozen=True, slots=True)
class Network:
    """The nodes of one line, what joins them, and the leakage into or out of each."""

    branches: tuple[Branch, ...]
    links: tuple[Link, ...]
    leakage_amps: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class Solution:
    """The voltage range of each node, and the largest current through each branch."""

    volts: tuple[Range, ...]
    amps: tuple[float, ...]


# A node behind a transistor that is off may float. This resistance to ground gives it a
# voltage and takes no current that counts.
_FLOATING_OHMS = 1e12


def joined(network: Network, transistors: Sequence[Transistor]) -> Network:
    """The same network with each transistor as what it is at these voltages.

    One that is off is nothing. One whose gate is far enough above its source is a resistor. So
    is one whose source is above its drain, because of the diode between them, whose loss is
    left out. But no channel lifts its source to more than its gate less the threshold.
    """
    if not transistors:
        return network
    ends = (
        Branch(each.drain, 0.0, (_FLOATING_OHMS, _FLOATING_OHMS))
        for each in transistors
    )
    network = replace(network, branches=(*network.branches, *ends))
    for each in transistors:
        volts = _without_leakage(network).volts
        through_diode = volts[each.source][1] > volts[each.drain][0]
        most_volts = each.gate_volts - each.threshold_volts
        if not through_diode and volts[each.source][0] >= most_volts:
            continue
        link = Link(each.source, each.drain, each.ohms)
        linked = replace(network, links=(*network.links, link))
        if through_diode or _without_leakage(linked).volts[each.source][1] < most_volts:
            network = linked
        else:
            follower = Branch(each.source, most_volts, each.ohms)
            network = replace(network, branches=(*network.branches, follower))
    return network


def _without_leakage(network: Network) -> Solution:
    return solve(replace(network, leakage_amps=(0.0,) * len(network.leakage_amps)))


@cache
def solve(network: Network) -> Solution:
    """Kirchhoff's current law for each combination of smallest and largest resistors.

    Every voltage rises or falls steadily with each resistor and rises with each leakage
    current, so the extremes are among these combinations. The nodes must be joined, and at
    least one branch must hold them.
    """
    resistors = (*network.branches, *network.links)
    siemens: Array = 1 / np.array(list(product(*(part.ohms for part in resistors))))
    nodes = len(network.leakage_amps)
    matrix = np.zeros((len(siemens), nodes, nodes))
    amps_in = np.zeros((len(siemens), nodes))
    for index, branch in enumerate(network.branches):
        matrix[:, branch.node, branch.node] += siemens[:, index]
        amps_in[:, branch.node] += siemens[:, index] * branch.volts
    for index, link in enumerate(network.links, start=len(network.branches)):
        for near, far in ((link.first, link.second), (link.second, link.first)):
            matrix[:, near, near] += siemens[:, index]
            matrix[:, near, far] -= siemens[:, index]
    leakage = np.array(network.leakage_amps)
    amps_in = np.stack([amps_in - leakage, amps_in + leakage])
    volts: Array = np.linalg.solve(matrix, amps_in[..., None])[..., 0]
    return Solution(
        volts=tuple(
            (float(volts[..., node].min()), float(volts[..., node].max()))
            for node in range(nodes)
        ),
        amps=tuple(
            float(
                np.max(
                    np.abs(volts[..., branch.node] - branch.volts) * siemens[:, index]
                )
            )
            for index, branch in enumerate(network.branches)
        ),
    )
