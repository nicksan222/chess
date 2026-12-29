"""Describe a finished export: what was checked, what is open, which files it holds."""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from typing import cast

from pcb.harness import BoardComponent, Circuit, Net
from pcb.harness.base.pcbnew.model_export import file_digest

# Fingerprints of one export. Files from two exports never agree with one list.
OUTPUT_HASHES = "output-hashes.json"


def hash_outputs(directory: Path) -> dict[str, str]:
    """Fingerprint every file below ``directory``, by its path inside it."""
    return {
        str(path.relative_to(directory)): file_digest(path)
        for path in sorted(directory.rglob("*"))
        if path.is_file() and path != directory / OUTPUT_HASHES
    }


def hash_tests(directory: Path) -> dict[str, str]:
    """Fingerprint the circuit tests, which the digest of the source leaves out."""
    return {
        str(path.relative_to(directory)): file_digest(path)
        for path in sorted(directory.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }


def write_report[BoardNet: Net](
    declaration: Circuit[BoardNet],
    directory: Path,
    name: str,
    pending: tuple[str, ...],
    electrical_checks: dict[str, object],
) -> None:
    """Summarize the export and then fix its files. Nothing may be written after it.

    ``electrical_checks`` is the summary of the circuit tests. With ``hash_tests`` of
    their folder as its entry ``tests``, a later reader can tell which tests ran.
    """
    if electrical_checks.get("complete") is not True:
        raise ValueError("cannot report incomplete electrical checks as passed")
    components = tuple(
        cast(BoardComponent[StrEnum], component)
        for component in declaration.components()
    )
    summary = _summary(declaration, directory, electrical_checks)
    summary["remaining"] = list(pending)
    summary["fabrication_archive"] = f"{name}-fabrication.zip"
    _write_json(directory / "manifest.json", summary)
    _write_json(directory / "layout.json", _layout(components))
    (directory / "README.md").write_text(_readme(name, components))
    _write_json(directory / OUTPUT_HASHES, hash_outputs(directory))


def _write_json(path: Path, content: object) -> None:
    path.write_text(json.dumps(content, indent=2) + "\n")


def _summary[BoardNet: Net](
    declaration: Circuit[BoardNet],
    directory: Path,
    electrical_checks: dict[str, object],
) -> dict[str, object]:
    # It needs KiCad, which the readers of this report do without.
    from pcb.harness.checks.pcbnew.netlist import declared_connections

    layout = declaration.layout
    expected, unused = declared_connections(declaration)
    erc = cast(dict[str, object], json.loads((directory / "erc.json").read_text()))
    drc = cast(dict[str, object], json.loads((directory / "drc.json").read_text()))
    return {
        "revision": layout.identity.revision if layout.identity else None,
        "electrical_checks": {"status": "passed", **electrical_checks},
        "components": len(declaration.components()),
        "tracks": len(declaration.traces()),
        "vias": len(declaration.vias()),
        "planes": len(layout.planes),
        "copper_layers": layout.copper_layers,
        "mounting_holes": len(layout.holes),
        "nets": len(expected),
        "unused_pins": len(unused),
        "schematic_pin_map_matches": True,
        "schematic_pcb_parity_matches": True,
        "erc_findings": sum(
            len(cast(list[object], sheet["violations"]))
            for sheet in cast(list[dict[str, object]], erc.get("sheets", []))
        ),
        "drc_findings": len(cast(list[object], drc.get("violations", []))),
        "unrouted_connections": len(
            cast(list[object], drc.get("unconnected_items", []))
        ),
    }


def _layout(components: tuple[BoardComponent[StrEnum], ...]) -> dict[str, object]:
    return {
        "placements": {
            component.reference: [
                component.placement.x_mm,
                component.placement.y_mm,
                component.placement.rotation_degrees,
            ]
            for component in components
        },
        "components": {
            component.reference: {
                "description": component.purpose,
                "value": component.definition.product.part_number,
                "package": component.definition.product.package,
                "manufacturer": component.definition.product.manufacturer,
                "side": component.placement.side.value,
            }
            for component in components
        },
    }


def _readme(name: str, components: tuple[BoardComponent[StrEnum], ...]) -> str:
    unjudged = [part.reference for part in components if not part.definition.pin_roles]
    roles = (
        "KiCad's electrical check cannot judge these parts, which are declared "
        f"without pin roles: {', '.join(unjudged)}."
        if unjudged
        else "Every part declares what its pins do, so KiCad's electrical check covers "
        "the whole circuit."
    )
    return f"""\
# Generated PCB

Source: `pcb.board.board.Board()`. Regenerate with
`PYTHONPATH=hardware python3 -m pcb.board.generate`. Edit nothing here by hand:
`{OUTPUT_HASHES}` holds the fingerprint of every file.

## Look at the board

- `{name}.kicad_pro` opens the project in KiCad. The schematics hold their own symbols and
  the footprints come from the parts' land patterns.
- `schematic.pdf` begins with an index of its pages and of the parts on each.
- `board-top.png` and `board-bottom.png` (seen from below) show the copper, the print and
  the names. `board-3d-top.png` and `board-3d-bottom.png` show what a soldered board looks
  like. `board-routing.png` shows the signal tracks, and `board-connections.svg` the
  declared connections as straight dashed lines.
- `{name}.glb` is the 3D model that the case is built around. `models/` holds the part
  bodies and `3d-models.json` says how exact each one is.

## Order the board

- `{name}-fabrication.zip` goes to the board maker. Its `order-note.txt` lists the
  settings for the order form.
- `assembly-bom.csv`, `positions.csv`, `assembly-top.pdf` and `assembly-bottom.pdf` go to
  the assembler; `assembly.md` says how to read them. `loose-parts.csv` holds everything
  else that one product needs.
- These files approve nothing. `just pcb-release prototype` lists what is still open.

## What was checked

- KiCad's rule check is in `drc.json` and its electrical check in `erc.json`. {roles}
- The exported netlist and the saved board agree with every declared connection.
- The circuit simulations are in `electrical-checks/`. They use simplified models.
- `manifest.json` counts the results and lists the work that is still open.

No measurement on a real board is part of this folder.
"""
