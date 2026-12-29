"""Compare the files for the factory with the circuit that they have to become.

The files are read as a factory reads them. What they must show comes from the declared
pins, tracks and vias, from the drawings of the parts and from tables that each board
writes by hand, never from the exporter.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import cast

from pcb.harness.base.circuit import Circuit
from pcb.harness.base.component import BoardComponent
from pcb.harness.base.connections import Endpoint
from pcb.harness.base.geometry import Side
from pcb.harness.base.net import Net

from .edges import edge_findings
from .facts import BoardFacts, FileLimits
from .gaps import is_below
from .holes import bare_hole_findings, hole_findings
from .legend import legend_findings
from .note import note_findings
from .openings import opening_findings
from .order_files import OrderFiles, read_order_files
from .planes import plane_findings
from .prints import drawing_findings, print_findings
from .tracks import track_findings
from .wanted import WantedBoard
from .wiring import Wiring, declared_nets

# Gaps up to this are measured, also where they are wide enough, to name the finest one.
_MEASURED_GAPS_MM = 0.25


@dataclass(frozen=True)
class Comparison:
    """What is wrong with the files, and one line about what was compared."""

    findings: tuple[str, ...]
    summary: str


def compare[BoardNet: Net](
    circuit: Circuit[BoardNet], facts: BoardFacts, directory: Path, name: str
) -> Comparison:
    """Read the order files in the directory. A file that cannot be read stops this.

    The circuit must be routed, because its tracks and vias are compared too.
    """
    files = read_order_files(directory, name, circuit.layout.copper_layers)
    wanted = WantedBoard.of(circuit, files.parts)
    nets = declared_nets(circuit)
    limits = facts.limits
    wiring = Wiring.read(
        files.copper,
        [hole.shape() for hole in files.holes if hole.plated],
        {
            pad: nets[pad.pin]
            for pad in wanted.pads
            if pad.pad.plated and pad.pin in nets
        },
        max(limits.gap_mm, _MEASURED_GAPS_MM),
    )
    assert circuit.outline is not None
    findings = (
        *_list_findings(circuit, files),
        *_pin_findings(wanted, nets),
        *hole_findings(files.holes, wanted.holes, facts.holes, limits.hole_gap_mm),
        *bare_hole_findings(files.holes, files.copper, limits.hole_gap_mm),
        *_copper_findings(files, wanted),
        *wiring.joined_findings(),
        *wiring.open_findings(limits.joint_mm),
        *_gap_findings(wiring, limits),
        *plane_findings(wiring, facts.planes),
        *edge_findings(files.edge, circuit.outline, files.copper, limits.edge_gap_mm),
        *_solder_findings(files, wanted, wiring, limits),
        *legend_findings(files.legend[Side.TOP], Side.TOP, circuit),
        *legend_findings(files.legend[Side.BOTTOM], Side.BOTTOM, circuit),
        *note_findings(files.note, circuit, facts.note_lines),
    )
    return Comparison(findings, _summary(wiring))


def _list_findings[BoardNet: Net](
    circuit: Circuit[BoardNet], files: OrderFiles
) -> Iterator[str]:
    """What the copper cannot tell about the lists for the assembler.

    Two resistors have the same pads, and the holes of a part with legs are open on both
    faces.
    """
    declared = {
        part.reference: cast(BoardComponent[StrEnum], part)
        for part in circuit.components()
    }
    for placed in files.parts:
        if part := declared.get(placed.reference):
            number, side = part.definition.product.part_number, part.placement.side
            if placed.part_number != number:
                yield (
                    f"{part.reference}: the lists order {placed.part_number}, but the "
                    f"circuit has {number}"
                )
            if placed.side is not side:
                yield (
                    f"{part.reference}: positions.csv puts it on the {placed.side} side, "
                    f"but the circuit on the {side} side"
                )


def _pin_findings(wanted: WantedBoard, nets: Mapping[Endpoint, str]) -> Iterator[str]:
    """The lists for the assembler must bring every pin, and none that nobody knows."""
    placed = {pad.pin for pad in wanted.pads}
    for pin in sorted(nets.keys() - placed):
        yield f"{pin.reference}.{pin.pin}: no part in positions.csv brings this pin"
    for pin in sorted(placed - nets.keys()):
        yield f"{pin.reference}.{pin.pin}: the circuit has no such pin"


def _copper_findings(files: OrderFiles, wanted: WantedBoard) -> Iterator[str]:
    """Every layer holds its pads, vias and tracks in full size, and no other."""
    faces = (Side.TOP, *(None for _ in files.copper[2:]), Side.BOTTOM)
    for file, face, tracks in zip(files.copper, faces, wanted.tracks, strict=True):
        yield from print_findings(file, tuple(wanted.copper(face)))
        yield from track_findings(file, tracks)


def _gap_findings(wiring: Wiring, limits: FileLimits) -> Iterator[str]:
    for gap in wiring.gaps():
        if is_below(gap.millimetres, limits.gap_mm):
            yield f"only {gap}, and {limits.gap_mm} mm is the least"


def _solder_findings(
    files: OrderFiles, wanted: WantedBoard, wiring: Wiring, limits: FileLimits
) -> Iterator[str]:
    for side in Side:
        yield from print_findings(files.mask[side], tuple(wanted.mask(side)))
        yield from print_findings(files.paste[side], tuple(wanted.paste(side)))
        yield from drawing_findings(files.mask[side])
        yield from drawing_findings(files.paste[side])
        yield from opening_findings(
            files.mask[side],
            side,
            wiring,
            [via.hole for via in wanted.vias],
            limits,
        )


def _summary(wiring: Wiring) -> str:
    finest = min(wiring.gaps(), key=lambda gap: gap.millimetres, default=None)
    return (
        f"{len(wiring.contacts)} pads on {len(wiring.nets)} pieces of copper for "
        f"{len(set(wiring.contacts.values()))} nets and open pins; finest gap "
        f"{finest or f'over {_MEASURED_GAPS_MM} mm'}"
    )
