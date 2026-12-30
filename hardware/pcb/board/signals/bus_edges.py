"""Simulate how a bus line falls at every chip along its routed tree.

A chip pulls the released line low, and the edge runs along a track that branches at every
other chip and has no resistor against reflections. Each piece of track becomes a chain of
coils and capacitors, with the values of `outer_track.py`.

Assumed: how strong and how fast the chips pull at most, as in `clock_edges.py`. The model
leaves out the coil of a via and the protection diodes, which would end the ringing sooner.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import product
from math import ceil

from pcb.harness import Endpoint
from pcb.harness.base.spice.render.program import SpiceProgram
from pcb.harness.checks.pcbnew.bus_timing import VIA_PF
from pcb.harness.checks.pcbnew.net_routes import NetRoute

from .clock_edges import PI_5_STRONG_OUTPUT, PI_OUTPUT
from .levels.chips import EXPANDER_SINK
from .outer_track import IMPEDANCES, outer_track

# The resistance of an output, and how long its edge takes in seconds.
type Pull = tuple[float, float]

SUPPLY_VOLTS = 3.3
# The strongest output of the older models with the fastest edge, and that of a Pi 5. The I2C
# pins of a Pi 5 keep the slow slew rate that they have after a reset (RP1 Peripherals,
# table 21). Nobody says how slow it is: assumed is 3 ns, and from 2 ns down the bus would ring
# for about 5 ns longer than its chips are sure to ignore.
STRONG_PULLS: tuple[Pull, ...] = (
    (PI_OUTPUT.ohms[0], PI_OUTPUT.edge_seconds[0]),
    (PI_5_STRONG_OUTPUT.ohms[0], PI_OUTPUT.edge_seconds[1]),
)
# The weakest output of an expander and that of a Pi, with the slowest edge. With the Pi the
# sensor bus takes about 80 ns to fall, but once a chip reads low, the line settles within
# 11 ns.
WEAK_PULLS: tuple[Pull, ...] = (
    (EXPANDER_SINK.ohms[1], PI_OUTPUT.edge_seconds[1]),
    (PI_OUTPUT.ohms[1], PI_OUTPUT.edge_seconds[1]),
)
# A tenth of what an edge of 1 ns covers on a track.
SECTION_MM = 15.0
# Finer steps give the same times. With 100 ps a slow fall comes out up to 3 ns too short.
STEP_SECONDS = 20e-12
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
        tracks = sum(
            track.length_mm * outer_track(track.width_mm).picofarads
            for track in self.route.tracks
        )
        pins = sum(pin.picofarads for pin in self.inputs.values())
        return tracks + len(self.route.vias) * VIA_PF + pins


def falling_programs(
    line: BusLine,
    pulled_by: Endpoint,
    pulls: Sequence[Pull],
    *,
    most_seconds: float,
    most_spike_seconds: float,
) -> Iterator[SpiceProgram]:
    """One program for each strength of the chip and each impedance of the tracks.

    Results are named after the parts. Each is the time from the start of the edge until
    this part reads low for good. The one that ends in ``spike`` leaves out the time before
    the part first reads low.
    """
    for (ohms, edge_seconds), impedance in product(pulls, IMPEDANCES):
        program = SpiceProgram(
            f"{pulled_by} pulls through {ohms:.0f} ohm, impedance x {impedance}",
            rows=[
                f"Vsupply supply 0 {SUPPLY_VOLTS}",
                f"Rpull_up supply {_node(line, line.pull_up_at)} {line.pull_up_ohms}",
                f"Vchip chip 0 PULSE({SUPPLY_VOLTS} 0 0 {edge_seconds} 1n 1 2)",
                f"Rchip chip {_node(line, pulled_by)} {ohms}",
                *_tree(line, impedance),
                f".tran {STEP_SECONDS} {END_SECONDS} 0 {STEP_SECONDS}",
            ],
        )
        for pin, bus_input in line.inputs.items():
            name = pin.reference.lower()
            low = f"when v({_node(line, pin)})={bus_input.low_volts}"
            program.controls += [
                f"meas tran first_{name} {low} cross=1",
                f"meas tran result_{name} {low} cross=last",
                f"let result_{name}_spike = result_{name} - first_{name}",
            ]
            program.expect(name, 0, most_seconds)
            program.expect(f"{name}_spike", 0, most_spike_seconds)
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
        copper = outer_track(track.width_mm)
        section_mm = track.length_mm / sections
        picofarads = section_mm * copper.picofarads
        nanohenries = section_mm * copper.nanohenries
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
