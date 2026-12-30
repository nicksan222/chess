"""The archive for the board maker: checked Gerber and drill files and an order note.

Every number on the note comes from the board's declaration, so the order form is filled
in from the same source as the files it goes with.
"""

import math
import re
from dataclasses import dataclass
from enum import StrEnum
from itertools import combinations, product
from pathlib import Path
from typing import Protocol
from zipfile import ZIP_DEFLATED, ZipFile

from ...circuit import Circuit
from ...component import BoardComponent
from ...geometry import Side
from ...net import Net
from ..layout import BoardLayout
from ..outline import BoardOutline
from ..pad import Pad, PadKind
from ..stackup import StackKind, StackLayer, Stackup
from .bom import bought_parts

ORDER_NOTE = "order-note.txt"
NOT_DECLARED = "not declared"
DO_NOT_ORDER = "Do not order yet:"  # Heads the open work, if there is any.
# The openings are as large as the pads, also between contacts that stand 0.5 mm apart, so the
# stencil is a thin one.
STENCIL_MM = 0.1
_OUNCE_MM = 0.035
_COPPER_WEIGHTS_OZ = (0.5, 1.0, 2.0)
# What the name of a stack says about the board, as in "6 layers, 1.6 mm, number 1".
_NAMED_LAYERS = re.compile(r"(\d+) layers\b")
_NAMED_THICKNESS = re.compile(r"(\d+(?:\.\d+)?) mm\b")
_THICKNESS_ROUNDING_MM = 0.1  # Makers sell a board of 1.55 mm as one of 1.6 mm.
# Narrower strips of solder mask are named on the note. PCBWay's rule is 4 mil, 0.10 mm, so
# strips near that width can be lost, and then solder joins the contacts.
_FINE_MASK_MM = 0.15
# A slot milled along a path. A program that knows only drill hits (a slot is then G85)
# skips these lines without a word, and the slot is missing on the board.
_ROUTING_MOVE = re.compile(r"^(G00|M15)", re.MULTILINE)


class ToolRunner(Protocol):
    """Run one KiCad command for a directory and fail when the command fails."""

    def __call__(self, directory: Path, *arguments: str) -> None: ...


@dataclass(frozen=True)
class FabricationPackage:
    """What the files are called, and what the layout itself does not know."""

    name: str
    pending: tuple[str, ...]  # Work on the board that must end before an order.
    stack_name: str = ""  # How the maker's own table of stacks calls the declared one.
    print_note: str = ""  # What someone could take for the name of a part.


def fabrication_layers(copper_layers: int) -> tuple[str, ...]:
    """The layers a maker needs, with the copper first and from top to bottom."""
    if copper_layers not in (2, 4, 6, 8):
        raise ValueError("unsupported copper layer count")
    return (
        "F.Cu",
        *(f"In{index}.Cu" for index in range(1, copper_layers - 1)),
        "B.Cu",
        "F.Mask",
        "B.Mask",
        "F.SilkS",
        "B.SilkS",
        "Edge.Cuts",
        "F.Paste",
        "B.Paste",
    )


def fabrication_files(name: str, copper_layers: int) -> tuple[str, ...]:
    """Everything that belongs in the archive, by file name."""
    layers = fabrication_layers(copper_layers)
    return (
        *(_gerber(name, layer) for layer in layers),
        *(_drill(name, plating) for plating in ("PTH", "NPTH")),
        ORDER_NOTE,
    )


def _gerber(name: str, layer: str) -> str:
    """KiCad's own file name for a plotted layer."""
    return f"{name}-{layer.replace('.', '_').replace('_SilkS', '_Silkscreen')}.gbr"


def _drill(name: str, plating: str) -> str:
    return f"{name}-{plating}.drl"


def package_fabrication(
    directory: Path, name: str, layers: tuple[str, ...], archive: Path
) -> None:
    """Pack the needed files, after rejecting missing or truncated ones.

    KiCad also writes a job file and a drill report. They stay outside, so that the order
    note is the only place with settings.
    """
    gerbers = tuple(_gerber(name, layer) for layer in layers)
    drills = tuple(_drill(name, plating) for plating in ("PTH", "NPTH"))
    for member in (*gerbers, *drills, ORDER_NOTE):
        if not (directory / member).is_file():
            raise ValueError(f"missing fabrication file: {member}")
    for member in gerbers:
        content = (directory / member).read_text()
        if "%FS" not in content or not content.rstrip().endswith("M02*"):
            raise ValueError(f"invalid Gerber file: {member}")
    for member in drills:
        content = (directory / member).read_text()
        if not content.startswith("M48") or not content.rstrip().endswith("M30"):
            raise ValueError(f"invalid drill file: {member}")
        if _ROUTING_MOVE.search(content):
            raise ValueError(f"{member}: a slot must be a G85 drill hit")
    with ZipFile(archive, "w", ZIP_DEFLATED) as output:
        for member in (*gerbers, *drills, ORDER_NOTE):
            output.write(directory / member, member)


def write_fabrication[BoardNet: Net](
    circuit: Circuit[BoardNet],
    board: Path,
    directory: Path,
    package: FabricationPackage,
    run: ToolRunner,
) -> Path:
    """Export the checked board and pack it for the maker."""
    layers = fabrication_layers(circuit.layout.copper_layers)
    cam = directory / "fabrication"
    cam.mkdir()
    run(
        directory,
        "kicad-cli",
        "pcb",
        "export",
        "gerbers",
        "--layers",
        ",".join(layers),
        "--no-x2",
        "--no-protel-ext",
        "--subtract-soldermask",
        "-o",
        str(cam) + "/",
        str(board),
    )
    run(
        directory,
        "kicad-cli",
        "pcb",
        "export",
        "drill",
        "--format",
        "excellon",
        "--excellon-units",
        "mm",
        "--excellon-separate-th",
        "--excellon-oval-format",
        "alternate",  # A slot is then one drill hit from end to end, not a milled path.
        "--generate-report",
        "--report-path",
        str(cam / "drill-report.txt"),
        "-o",
        str(cam) + "/",
        str(board),
    )
    (cam / ORDER_NOTE).write_text(order_note(circuit, package))
    archive = directory / f"{package.name}-fabrication.zip"
    package_fabrication(cam, package.name, layers, archive)
    return archive


def order_note[BoardNet: Net](
    circuit: Circuit[BoardNet], package: FabricationPackage
) -> str:
    """The settings for the order form, and what the maker must not "correct"."""
    outline = circuit.outline
    if outline is None:
        raise ValueError("an order note needs a board outline")
    parts = bought_parts(circuit)
    sections = (
        (f"{package.name}: order note",),
        (
            "Choose these settings on the order form. The note approves nothing: compare",
            "the maker's answers with it before you pay.",
        ),
        _board_lines(circuit.layout, outline, package.stack_name),
        _sheet_lines(circuit.layout.stackup),
        _mask_lines(parts),
        _edge_lines(parts, outline),
        _assembly_lines(parts, package.print_note),
        (
            "Gerber files are RS-274X, drill files Excellon with separate plated and",
            "unplated holes. All use millimetres and one origin.",
        ),
        (DO_NOT_ORDER, *(f"- {item}" for item in package.pending))
        if package.pending
        else (),
    )
    return "\n\n".join("\n".join(lines) for lines in sections if lines) + "\n"


def _board_lines[BoardNet: Net](
    layout: BoardLayout[BoardNet], outline: BoardOutline, stack_name: str
) -> tuple[str, ...]:
    """The bare board. A setting that nobody declared is named as such, not left out."""
    _require_matching_stack(stack_name, layout.copper_layers, layout.thickness_mm)
    copper = fabrication_layers(layout.copper_layers)[: layout.copper_layers]
    openings = len(outline.cutouts)
    return (
        f"Identity: {layout.identity.legend() if layout.identity else NOT_DECLARED}",
        f"Size: {outline.width_mm:g} x {outline.height_mm:g} mm",
        f"Thickness: {_thickness(layout, stack_name)}",
        f"Layers: {layout.copper_layers}, top to bottom {', '.join(copper)}",
        f"Layer stack: {stack_name or NOT_DECLARED}",
        f"Copper: {_copper_weights(layout.stackup)}",
        f"Surface finish: {layout.stackup.finish if layout.stackup else NOT_DECLARED}",
        f"Solder mask: {(layout.stackup and layout.stackup.mask_color) or NOT_DECLARED}",
        "Print: white, both sides",
        "Order number: none on the board",
        *(
            (f"Openings: mill out the {openings} inside the outline",)
            if openings
            else ()
        ),
        f"Paste layers: final. Cut the stencil 1:1, {STENCIL_MM} mm thick.",
    )


def _thickness[BoardNet: Net](layout: BoardLayout[BoardNet], stack_name: str) -> str:
    """The form offers rounded thicknesses, and the maker's table names the board by one."""
    finished = layout.stackup.thickness_mm() if layout.stackup else layout.thickness_mm
    named = _NAMED_THICKNESS.search(stack_name)
    on_form = named[1] if named else f"{finished:g}"
    return f"{on_form} mm on the form (this stack is {finished:.2f} mm finished)"


def _require_matching_stack(name: str, layers: int, thickness_mm: float) -> None:
    """Refuse a stack name that speaks of another board. It may leave either number out."""
    named_layers = _NAMED_LAYERS.search(name)
    named_mm = _NAMED_THICKNESS.search(name)
    if (named_layers and int(named_layers[1]) != layers) or (
        named_mm and abs(float(named_mm[1]) - thickness_mm) > _THICKNESS_ROUNDING_MM
    ):
        raise ValueError(
            f"stack {name!r} is not a board of {layers} layers and {thickness_mm:g} mm"
        )


def _sheet_lines(stackup: Stackup | None) -> tuple[str, ...]:
    """Every sheet, because a maker may press another stack under the same name."""
    if stackup is None:
        return ()
    return (
        "The layer stack from top to bottom. Tell us before you press another one:",
        *(
            f"- {layer.name}: {layer.thickness_mm:g} mm, {_material(layer)}"
            for layer in stackup.layers
        ),
    )


def _material(layer: StackLayer) -> str:
    if layer.epsilon_r is None:
        return layer.kind.replace("_", " ")
    return f"{layer.material}, Dk {layer.epsilon_r:g}"


def _mask_lines(parts: tuple[BoardComponent[StrEnum], ...]) -> tuple[str, ...]:
    """The parts whose contacts would short with solder if the mask between them went."""
    fine = [(part, _mask_strip_mm(part)) for part in parts]
    return tuple(
        f"{_name(part)}: keep the solder mask between the contacts. The strips are "
        f"{width_mm:.2f} mm wide."
        for part, width_mm in fine
        if width_mm < _FINE_MASK_MM
    )


def _mask_strip_mm(part: BoardComponent[StrEnum]) -> float:
    """The narrowest strip of solder mask between two surface contacts of a part."""
    pattern = part.definition.land_pattern
    contacts = [
        pad
        for pad in (pattern.contacts if pattern else ())
        if pad.kind is PadKind.SURFACE
    ]
    return min(
        (
            _mask_between_mm(first, second)
            for first, second in combinations(contacts, 2)
            # Two contacts of a USB-C socket can share one pad.
            if first.center != second.center
        ),
        default=math.inf,
    )


def _mask_between_mm(first: Pad[StrEnum], second: Pad[StrEnum]) -> float:
    margins = sum(pad.solder_mask_margin_mm or 0.0 for pad in (first, second))
    across = abs(first.center.x_mm - second.center.x_mm)
    along = abs(first.center.y_mm - second.center.y_mm)
    return max(
        across - (first.width_mm + second.width_mm) / 2 - margins,
        along - (first.height_mm + second.height_mm) / 2 - margins,
    )


def _copper_weights(stackup: Stackup | None) -> str:
    """Weights by the ounce, as makers sell copper that presses a little thinner."""
    if stackup is None:
        return NOT_DECLARED
    ounces = [
        min(
            _COPPER_WEIGHTS_OZ,
            key=lambda ounce, layer=layer: abs(ounce * _OUNCE_MM - layer.thickness_mm),
        )
        for layer in stackup.layers
        if layer.kind is StackKind.COPPER
    ]
    outside, inside = {ounces[0], ounces[-1]}, set(ounces[1:-1])
    return ", ".join(
        f"{' and '.join(f'{ounce:g}' for ounce in sorted(weights))} oz {where}"
        for weights, where in ((outside, "outside"), (inside, "inside"))
        if weights
    )


def _edge_lines(
    parts: tuple[BoardComponent[StrEnum], ...], outline: BoardOutline
) -> tuple[str, ...]:
    """Where rails go, and which parts are meant to stand past the edge."""
    overhangs = [
        (part, side, distance)
        for part in parts
        for side, distance in _overhangs(part, outline).items()
        if distance > 0
    ]
    blocked = {side for _, side, _ in overhangs}
    pairs = (
        (outline.height_mm, ("left", "right")),
        (outline.width_mm, ("upper", "lower")),
    )
    free = [(length, pair) for length, pair in pairs if not blocked & set(pair)]
    if not free:
        names = ", ".join(part.reference for part, _, _ in overhangs)
        raise ValueError(f"no two opposite sides are free for edge rails: {names}")
    length, pair = max(free)
    return (
        f"Edge rails: on the two {length:g} mm sides, {' and '.join(pair)} seen from above",
        "Please add the rails yourself, and remove them after assembly: the board does not",
        "fit into its case with them.",
        *(
            f"{_name(part)} reaches {distance:g} mm past the {side} side. That is "
            "intended: do not move it."
            for part, side, distance in overhangs
        ),
    )


def _overhangs(
    part: BoardComponent[StrEnum], outline: BoardOutline
) -> dict[str, float]:
    """How far the body passes each side of the board, to a hundredth of a millimetre."""
    length, width, _ = part.definition.product.body_mm
    corners = [
        part.local_point(x * length / 2, y * width / 2)
        for x, y in product((-1, 1), repeat=2)
    ]
    right, upper = outline.width_mm / 2, outline.height_mm / 2
    return {
        "left": round(max(-corner.x_mm for corner in corners) - right, 2),
        "right": round(max(corner.x_mm for corner in corners) - right, 2),
        "upper": round(max(corner.y_mm for corner in corners) - upper, 2),
        "lower": round(max(-corner.y_mm for corner in corners) - upper, 2),
    }


def _assembly_lines(
    parts: tuple[BoardComponent[StrEnum], ...], print_note: str
) -> tuple[str, ...]:
    """Which sides carry parts, and which joints a reflow oven alone does not make."""
    sides = {part.placement.side for part in parts}
    underside = [part for part in parts if part.placement.side is Side.BOTTOM]
    leaded = [
        part for part in underside if _solder_kinds(part) == {PadKind.THROUGH_HOLE}
    ]
    hybrid = [part for part in underside if len(_solder_kinds(part)) > 1]
    if len(sides) > 1:
        where = "both sides"
    else:
        where = "underside only" if underside else "top side only"
    return (
        f"Assembly: {where}",
        f"Through-hole parts on the underside: {_names(leaded)}",
        f"Surface parts on the underside with legs in holes: {_names(hybrid)}",
        "The assembly files are not in this archive: assembly-bom.csv, positions.csv,",
        "assembly-top.pdf and assembly-bottom.pdf.",
        *((print_note,) if print_note else ()),
        "Pin 1 and polarity of every part must agree with the marks on the board. Please",
        "send photos of both sides of the first board before you solder the others.",
    )


def _solder_kinds(part: BoardComponent[StrEnum]) -> set[PadKind]:
    pattern = part.definition.land_pattern
    return pattern.solder_kinds if pattern else set()


def _name(part: BoardComponent[StrEnum]) -> str:
    return f"{part.reference} ({part.definition.product.part_number})"


def _names(parts: list[BoardComponent[StrEnum]]) -> str:
    return ", ".join(map(_name, parts)) or "none"
