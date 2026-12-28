"""Simulate how a bus line falls at every chip along its routed tree.

A chip pulls the released line low, and the edge runs along a track that branches at every
other chip and has no resistor against reflections. Each piece of track becomes a chain of
coils and capacitors, with the values of `coupled_tracks.py`.

Assumed: how strong and how fast the chips pull at most, as in `clock_edges.py`. The model
leaves out the coil of a via and the protection diodes, which would end the ringing sooner.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from itertools import product
from math import ceil

from pcb.harness import Endpoint
from pcb.harness.base.spice.render.program import SpiceProgram
from pcb.harness.checks.pcbnew.bus_timing import VIA_PF
from pcb.harness.checks.pcbnew.coupled_tracks import coupled_tracks
from pcb.harness.checks.pcbnew.net_routes import NetRoute, RoutedTrack

from ..stackup import OUTER_DIELECTRIC
from .clock_edges import PI_OUTPUT
from .levels.chips import EXPANDER_SINK

SUPPLY_VOLTS = 3.3
# An expander sinks 3 mA at 0.4 V, less than the 4 mA that a Pi 4B is taken to sink.
WEAKEST_OHMS = EXPANDER_SINK.ohms[1]
# From the strongest output with the fastest edge to the weakest with the slowest.
PULLS = tuple(
    zip((PI_OUTPUT.ohms[0], WEAKEST_OHMS), PI_OUTPUT.edge_seconds, strict=True)
)
# The board is ordered without controlled impedance, so 15 % either way.
IMPEDANCES = (0.85, 1.15)
# A tenth of what an edge of 1 ns covers on a track.
SECTION_MM = 15.0
END_SECONDS = 100e-9


@dataclass(frozen=True)
class BusInput:
    """What one pin adds to the bus, and below which voltage it surely reads low."""

    picofarads: float
    low_volts: float


@dataclass(frozen=True)
class BusLine:
    """One line of a bus: its copper, all pins on it, and the resistor that lifts it."""

    route: NetRoute
    inputs: Mapping[Endpoint, BusInput]
    pull_up_at: Endpoint
    pull_up_ohms: float

    @property
    def picofarads(self) -> float:
        """All that a chip has to discharge."""
        tracks = sum(track.length_mm * _per_mm(track)[0] for track in self.route.tracks)
        pins = sum(pin.picofarads for pin in self.inputs.values())
        return tracks + len(self.route.vias) * VIA_PF + pins


def falling_programs(
    line: BusLine, pulled_by: Endpoint, most_seconds: float
) -> Iterator[SpiceProgram]:
    """One program for each strength of the chip and each impedance of the tracks.

    Results are named after the parts. Each is the time from the start of the edge until
    this part reads low for good.
    """
    for (ohms, edge_seconds), impedance in product(PULLS, IMPEDANCES):
        program = SpiceProgram(
            f"{pulled_by} pulls through {ohms:.0f} ohm, impedance x {impedance}",
            rows=[
                f"Vsupply supply 0 {SUPPLY_VOLTS}",
                f"Rpull_up supply {_node(line, line.pull_up_at)} {line.pull_up_ohms}",
                f"Vchip chip 0 PULSE({SUPPLY_VOLTS} 0 0 {edge_seconds} 1n 1 2)",
                f"Rchip chip {_node(line, pulled_by)} {ohms}",
                *_tree(line, impedance),
                f".tran 100p {END_SECONDS} 0 100p",
            ],
        )
        for pin, bus_input in line.inputs.items():
            name = pin.reference.lower()
            program.controls.append(
                f"meas tran result_{name} when v({_node(line, pin)})="
                f"{bus_input.low_volts} cross=last"
            )
            program.expect(name, 0, most_seconds)
        yield program


def _node(line: BusLine, pin: Endpoint) -> str:
    return f"joint{line.route.pins[pin]}"


def _tree(line: BusLine, impedance: float) -> Iterator[str]:
    """Every track in sections, then the vias and pins as capacitors."""
    for index, track in enumerate(line.route.tracks):
        sections = ceil(track.length_mm / SECTION_MM)
        start, end = (f"joint{joint}" for joint in track.joints)
        inner = [f"track{index}_{section}" for section in range(1, sections)]
        nodes = [start, *inner, end]
        picofarads, nanohenries = (
            value * track.length_mm / sections for value in _per_mm(track)
        )
        for section in range(sections):
            left, right = nodes[section : section + 2]
            name = f"{index}_{section}"
            yield f"L{name} {left} {right} {nanohenries * impedance}n"
            for side, node in (("a", left), ("b", right)):
                yield f"C{name}{side} {node} 0 {picofarads / impedance / 2}p"
    for index, joint in enumerate(line.route.vias):
        yield f"Cvia{index} joint{joint} 0 {VIA_PF}p"
    for index, (pin, bus_input) in enumerate(line.inputs.items()):
        yield f"Cpin{index} {_node(line, pin)} 0 {bus_input.picofarads}p"


def _per_mm(track: RoutedTrack) -> tuple[float, float]:
    """Picofarads and nanohenries of a track that is alone."""
    alone = coupled_tracks((0.0,), (track.width_mm,), OUTER_DIELECTRIC)
    return alone.picofarads[0][0], alone.nanohenries[0][0]
