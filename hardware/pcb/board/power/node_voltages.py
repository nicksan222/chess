"""The steady voltage of every net, from the resistors of a circuit and its supplies.

Capacitors carry no steady current, and the pins of the chips take next to none, so the
resistors alone decide what a net without a supply or a driver settles at.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import cast

import numpy as np

from pcb.harness import Circuit, Net
from pcb.harness.components.resistor import Resistor, ResistorPin

# A closed contact, a drop of solder or a part that has failed as a short.
SHORT_OHMS = 1e-3


@dataclass(frozen=True)
class Link:
    """A way for steady current between two nets."""

    first: Net
    second: Net
    ohms: float


def resistor_links[AnyNet: Net](circuit: Circuit[AnyNet]) -> dict[str, Link]:
    """Every resistor of the circuit by its reference, with its nominal value."""
    return {
        part.reference: Link(
            part.net(ResistorPin.TERMINAL_A),
            part.net(ResistorPin.TERMINAL_B),
            part.resistance_ohms,
        )
        for part in circuit.components()
        if isinstance(part, Resistor)
    }


def node_volts(links: Iterable[Link], sources: Mapping[Net, float]) -> dict[Net, float]:
    """Solve Kirchhoff's current law for every net that the sources reach.

    A net that no source reaches floats, so it has no voltage and is left out.
    """
    links = tuple(links)
    reached = set(sources)
    while found := _neighbours(links, reached) - reached:
        reached |= found
    unknown = sorted(reached - sources.keys(), key=lambda net: net.label)
    rows = {net: row for row, net in enumerate(unknown)}
    siemens = np.zeros((len(rows), len(rows)))
    amps = np.zeros(len(rows))
    for link in links:
        for net, other in ((link.first, link.second), (link.second, link.first)):
            if net not in rows:
                continue
            siemens[rows[net], rows[net]] += 1 / link.ohms
            if other in rows:
                siemens[rows[net], rows[other]] -= 1 / link.ohms
            else:
                amps[rows[net]] += sources[other] / link.ohms
    volts = cast(list[float], np.linalg.solve(siemens, amps).tolist())
    return dict(sources) | dict(zip(unknown, volts, strict=True))


def _neighbours(links: Iterable[Link], reached: set[Net]) -> set[Net]:
    return {
        net
        for link in links
        if not reached.isdisjoint((link.first, link.second))
        for net in (link.first, link.second)
    }
