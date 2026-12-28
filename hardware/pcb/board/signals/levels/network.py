"""Solve the few resistors that hold one line, over every end of their tolerances."""

from dataclasses import dataclass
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
