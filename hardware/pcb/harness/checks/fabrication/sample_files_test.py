"""A small board with every kind of thing that the order files can hold, exported by KiCad.

The other tests here change its files as a mistake would, and expect the reader to notice.
"""

import subprocess
from collections.abc import Callable, Mapping
from dataclasses import replace
from pathlib import Path
from typing import cast
from zipfile import ZipFile

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    LandPattern,
    NoConnect,
    Pad,
    PadKind,
    PadShape,
    PasteOpening,
    Placement,
    Point,
    Side,
)
from pcb.harness.base.pcbnew.layout import BoardLayout, Fiducial, MountingHole, Plane
from pcb.harness.base.pcbnew.markings import PackageMarkings
from pcb.harness.base.pcbnew.outline import Cutout
from pcb.harness.base.pcbnew.render.assembly import write_assembly
from pcb.harness.base.pcbnew.render.bom_test import (
    LANDS,
    Nets,
    Pin,
    definition,
    order_board,
)
from pcb.harness.base.pcbnew.render.fabrication import (
    FabricationPackage,
    write_fabrication,
)
from pcb.harness.base.pcbnew.route import CopperLayer, Trace, Via
from pcb.harness.base.pcbnew.stackup import StackKind, StackLayer, Stackup
from shared.components import CAP_470U, DISPLAY_CONNECTOR, RES_1K

from .facts import BoardFacts, FileLimits
from .holes import HoleSize

NAME = "sample"
type Files = dict[str, str]
type Edit = Callable[[str], str]

_LEGS = {HoleSize(0.9, 0.9, plated=True): 2}
FACTS = BoardFacts(
    planes=({}, {"GND": (2000.0,)}, {"+5V": (2000.0,)}, {}),
    holes={
        "C1": _LEGS,
        "J1": _LEGS,
        "J2": {HoleSize(0.9, 1.2, plated=True): 1},
        "J3": _LEGS,
        "J4": {HoleSize(0.6, 0.6, plated=False): 1},
    },
    limits=FileLimits(
        joint_mm=0.09,
        gap_mm=0.15,
        hole_gap_mm=0.25,
        edge_gap_mm=0.2,
        mask_bridge_mm=0.10,
        opening_gap_mm=0.05,
    ),
    note_lines=(
        "Layer stack: 4 layers, 1.6 mm, number 1",
        "Edge rails: on the two 60 mm sides, left and right seen from above",
        "A1 to H8 are squares.",
    ),
)
# 1.55 mm in all. The copper inside is half as thick as the plated one outside.
_STACK = Stackup(
    (
        StackLayer("F.Cu", StackKind.COPPER, 0.035),
        StackLayer("Prepreg 1", StackKind.PREPREG, 0.2, "7628", 4.4),
        StackLayer("In1.Cu", StackKind.COPPER, 0.0175),
        StackLayer("Core", StackKind.CORE, 1.045, "FR4", 4.6),
        StackLayer("In2.Cu", StackKind.COPPER, 0.0175),
        StackLayer("Prepreg 2", StackKind.PREPREG, 0.2, "7628", 4.4),
        StackLayer("B.Cu", StackKind.COPPER, 0.035),
    ),
    finish="ENIG",
    mask_color="Green",
)
_PACKAGE = FabricationPackage(
    NAME, (), "4 layers, 1.6 mm, number 1", "A1 to H8 are squares."
)


# Two contacts with more room in the solder mask, and a plastic peg in a bare hole.
_CONTACTS_AND_PEG = (
    *(replace(contact, solder_mask_margin_mm=0.05) for contact in LANDS),
    Pad(
        Pin.B,
        Point(0, 1.4),
        0.6,
        0.6,
        PadKind.THROUGH_HOLE,
        PadShape.CIRCLE,
        0.6,
        "PEG",
        plated=False,
    ),
)
# The first contact of R1 to R3 gets its paste in two pieces that lie off its middle, so
# that a wrong turn or a missing mirror shows. The second one gets paste all over.
_PASTE_IN_PIECES = LandPattern(
    Pin,
    (
        replace(
            LANDS[0],
            paste_openings=(
                PasteOpening(Point(-0.2, 0.25), 0.4, 0.3),
                PasteOpening(Point(0.1, -0.25), 0.6, 0.3),
            ),
        ),
        LANDS[1],
    ),
)
# R1 to R3 get a dot at pin 1, and C1 a plus sign at its plus leg.
_MARKS = {
    RES_1K.key: PackageMarkings(pin_one=Point(-1, -0.6)),
    CAP_470U.key: PackageMarkings(polarity=Point(-1.25, -1.2)),
}


def sample_board(spare: Nets | None = None) -> Circuit[Nets]:
    """The parts of the purchase tests on four layers, with ground and +5V inside.

    A track and a via lead every surface contact to its plane. The second contact of J4 has
    no track. It stays open, unless a test wants it on the net ``spare``.
    """
    circuit = Circuit(
        Nets, outline=BoardOutline(40, 60, (Cutout(Point(-10, -15), 8, 8, 1.5),))
    )
    circuit.layout = BoardLayout(
        copper_layers=4,
        stackup=_STACK,
        edge_clearance_mm=FACTS.limits.edge_gap_mm,
        planes=(
            Plane(Nets.GROUND, CopperLayer.INNER_1),
            Plane(Nets.POWER, CopperLayer.INNER_2),
        ),
        holes=(MountingHole("H1", Point(0, 25), 4.2),),
        fiducials=(
            Fiducial("FID1", Point(-15, 10), Side.TOP),
            Fiducial("FID2", Point(15, 10), Side.BOTTOM),
        ),
    )
    for bought in cast(list[BoardComponent[Pin]], order_board().components()):
        # The reader refuses pads at odd angles, because no part of the real board has any.
        turn = round(bought.placement.rotation_degrees / 90) * 90
        placement = replace(bought.placement, rotation_degrees=turn)
        key = bought.definition.product.key
        part = circuit.place(
            BoardComponent,
            reference=bought.reference,
            definition=replace(
                bought.definition,
                markings=_MARKS.get(key, PackageMarkings()),
                land_pattern=_PASTE_IN_PIECES
                if key == RES_1K.key
                else bought.definition.land_pattern,
            ),
            placement=placement,
            purpose="fixture",
            pins=dict(bought.pins),
        )
        _lead_to_planes(circuit, part, (Pin.A, Pin.B))
    half_used = circuit.place(
        BoardComponent,
        reference="J4",
        definition=definition(DISPLAY_CONNECTOR, _CONTACTS_AND_PEG),
        placement=Placement(0, 0),
        purpose="fixture",
        pins={Pin.A: Nets.POWER, Pin.B: spare or NoConnect("spare")},
    )
    _lead_to_planes(circuit, half_used, (Pin.A,))
    return circuit


def _lead_to_planes(
    circuit: Circuit[Nets], part: BoardComponent[Pin], pins: tuple[Pin, ...]
) -> None:
    pattern = part.definition.land_pattern
    assert pattern is not None
    layer = CopperLayer.TOP if part.placement.side is Side.TOP else CopperLayer.BOTTOM
    for pad in pattern.pads:
        if pad.kind is PadKind.SURFACE and pad.pin in pins:
            net = Nets.POWER if pad.pin is Pin.A else Nets.GROUND
            beside = Point(2.2 * pad.center.x_mm, pad.center.y_mm)
            start, end = part.drawing_point(pad.center), part.drawing_point(beside)
            circuit.trace(Trace(net, start, end, layer, 0.3))
            circuit.via(Via(net, end, 0.6, 0.3))


def export_sample(directory: Path) -> Files:
    """What a generation writes: the members of the archive and the assembler's lists."""
    from pcb.harness.base.pcbnew.render.fill import fill_planes

    circuit, board = sample_board(), directory / f"{NAME}.kicad_pcb"
    circuit.write_board(board)
    fill_planes(board)

    def run(directory: Path, *arguments: str) -> None:
        subprocess.run(arguments, cwd=directory, check=True, capture_output=True)

    run(
        directory,
        *("kicad-cli", "pcb", "export", "pos", "--format", "csv", "--units", "mm"),
        *("-o", "positions.csv", str(board)),
    )
    write_assembly(circuit, directory)
    archive = write_fabrication(circuit, board, directory, _PACKAGE, run)
    with ZipFile(archive) as content:
        files = {name: content.read(name).decode() for name in content.namelist()}
    lists = ("positions.csv", "assembly-bom.csv")
    return files | {name: (directory / name).read_text() for name in lists}


def write_sample(files: Mapping[str, str], directory: Path) -> None:
    """Pack changed files again."""
    with ZipFile(directory / f"{NAME}-fabrication.zip", "w") as archive:
        for name, content in files.items():
            if name.endswith(".csv"):
                (directory / name).write_text(content)
            else:
                archive.writestr(name, content)
