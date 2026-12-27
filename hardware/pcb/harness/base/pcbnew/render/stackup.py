"""Write a declared layer stack into a saved KiCad board.

KiCad's Python interface does not expose the stack, so it is inserted into the
board file. KiCad reads it back like one entered in its own dialog and keeps it
in later saves and in the Gerber job file.
"""

from __future__ import annotations

from pathlib import Path

from ..stackup import StackKind, StackLayer, Stackup
from .schematic import quoted

_SETUP = "\t(setup\n"
_LAYER = "\t\t\t(layer {name}\n{facts}\t\t\t)\n"
# KiCad stores these values when none is given. They affect no check made here.
_DEFAULT_LOSS_TANGENT = {
    StackKind.CORE: 0.02,
    StackKind.PREPREG: 0.02,
    StackKind.SOLDER_MASK: 0.0,
}


def write_stackup(path: Path, stackup: Stackup) -> None:
    """Insert the stack at the start of the board's setup section."""
    source = path.read_text()
    if source.count(_SETUP) != 1:
        raise ValueError("KiCad board needs exactly one setup section")
    path.write_text(source.replace(_SETUP, _SETUP + stackup_block(stackup)))


def stackup_block(stackup: Stackup) -> str:
    """The stack in KiCad's own layout, between its paste and silkscreen layers."""
    dielectric = 0
    middle: list[str] = []
    for index, layer in enumerate(stackup.layers):
        if layer.kind is StackKind.COPPER:
            middle.append(_layer(layer.name, "copper", layer))
        elif layer.kind is StackKind.SOLDER_MASK:
            name, face = ("F.Mask", "Top") if index == 0 else ("B.Mask", "Bottom")
            middle.append(
                _layer(name, f"{face} Solder Mask", layer, stackup.mask_color)
            )
        else:
            dielectric += 1
            middle.append(_layer(f"dielectric {dielectric}", layer.kind.value, layer))
    return (
        "\t\t(stackup\n"
        + _layer("F.SilkS", "Top Silk Screen")
        + _layer("F.Paste", "Top Solder Paste")
        + "".join(middle)
        + _layer("B.Paste", "Bottom Solder Paste")
        + _layer("B.SilkS", "Bottom Silk Screen")
        + f"\t\t\t(copper_finish {quoted(stackup.finish)})\n"
        + "\t\t\t(dielectric_constraints no)\n\t\t)\n"
    )


def _layer(
    name: str, kind: str, layer: StackLayer | None = None, color: str = ""
) -> str:
    facts = [f"(type {quoted(kind)})"]
    if color:
        facts.append(f"(color {quoted(color)})")
    if layer is not None:
        facts.append(f"(thickness {_number(layer.thickness_mm)})")
        if layer.epsilon_r is not None:
            facts.append(f"(material {quoted(layer.material)})")
            facts.append(f"(epsilon_r {_number(layer.epsilon_r)})")
            loss_tangent = _DEFAULT_LOSS_TANGENT[layer.kind]
            facts.append(f"(loss_tangent {_number(loss_tangent)})")
    return _LAYER.format(
        name=quoted(name), facts="".join(f"\t\t\t\t{fact}\n" for fact in facts)
    )


def _number(value: float) -> str:
    """KiCad writes at most six decimals and no trailing zeros."""
    return f"{value:.6f}".rstrip("0").rstrip(".")
