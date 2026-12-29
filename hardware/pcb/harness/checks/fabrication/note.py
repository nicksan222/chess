"""Whether the order note says what the board declares.

People fill in PCBWay's order form with this text, so a wrong line becomes a wrong board.
What follows from the size and the layer stack is written here a second time, from what the
board declares. A person writes the lines that only one board has into its facts.
"""

import re
from collections.abc import Iterator, Sequence
from itertools import zip_longest

from pcb.harness.base.circuit import Circuit
from pcb.harness.base.net import Net
from pcb.harness.base.pcbnew.render.fabrication import ORDER_NOTE
from pcb.harness.base.pcbnew.stackup import StackKind, StackLayer, Stackup

# What PCBWay's order form offers for a board of FR4, read on 2026-12-29.
_THICKNESSES_MM = (0.4, 0.6, 0.8, 1.0, 1.2, 1.6, 2.0, 2.4)
_OUNCE_MM = 0.035
# What we ask of the shop for every board.
_REQUESTS = (
    "Please add the rails yourself, and remove them after assembly: the board does not",
    "fit into its case with them.",
    "The assembly files are not in this archive: assembly-bom.csv, positions.csv,",
    "assembly-top.pdf and assembly-bottom.pdf.",
    "Pin 1 and polarity of every part must agree with the marks on the board. Please",
    "send photos of both sides of the first board before you solder the others.",
)
_SHEET = re.compile(r"- .+: [\d.]+ mm, ")


def note_findings[BoardNet: Net](
    note: str, circuit: Circuit[BoardNet], by_hand: Sequence[str]
) -> Iterator[str]:
    """Look for every wanted line, and for a second one that says something else."""
    outline, stack = circuit.outline, circuit.layout.stackup
    if outline is None or stack is None:
        raise ValueError(f"{ORDER_NOTE} needs an outline and a layer stack")
    size = f"Size: {outline.width_mm:g} x {outline.height_mm:g} mm"
    lines = note.splitlines()
    for wanted in (size, *_stack_lines(stack), *by_hand, *_REQUESTS):
        label = wanted.partition(":")[0]
        said = [line for line in lines if line.partition(":")[0] == label]
        if said != [wanted]:
            yield f"{ORDER_NOTE}: says {' and '.join(said) or 'nothing'!r}, not {wanted!r}"
    sheets = filter(_SHEET.match, lines)
    for said, wanted in zip_longest(sheets, map(_sheet_line, stack.layers)):
        if said != wanted:
            yield f"{ORDER_NOTE}: says {said!r}, but the stack has {wanted!r}"


def _stack_lines(stack: Stackup) -> Iterator[str]:
    finished_mm = sum(layer.thickness_mm for layer in stack.layers)
    on_form_mm = min(_THICKNESSES_MM, key=lambda offered: abs(offered - finished_mm))
    yield (
        f"Thickness: {on_form_mm} mm on the form "
        f"(this stack is {finished_mm:.2f} mm finished)"
    )
    copper = [layer for layer in stack.layers if layer.kind is StackKind.COPPER]
    names = ", ".join(layer.name for layer in copper)
    yield f"Layers: {len(copper)}, top to bottom {names}"
    # Both faces have the same copper, and so have all layers inside.
    outside, inside = (_ounces(layer) for layer in copper[:2])
    yield f"Copper: {outside:g} oz outside, {inside:g} oz inside"
    yield f"Surface finish: {stack.finish}"
    yield f"Solder mask: {stack.mask_color}"


def _ounces(layer: StackLayer) -> float:
    """To the nearest half ounce, because pressed copper is a little thinner."""
    return round(2 * layer.thickness_mm / _OUNCE_MM) / 2


def _sheet_line(layer: StackLayer) -> str:
    material = str(layer.kind).replace("_", " ")
    if layer.epsilon_r is not None:
        material = f"{layer.material}, Dk {layer.epsilon_r:g}"
    return f"- {layer.name}: {layer.thickness_mm:g} mm, {material}"
