"""Self-contained connection schematics derived solely from component pin maps.

Symbols expose named package terminals with the electrical roles their component
declares. A component without roles keeps unspecified pins, which KiCad reports:
inventing electrical semantics here would make the rule check pass for nothing.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import cast

from ...circuit import Circuit
from ...component import BoardComponent
from ...connections import NetConnection
from ...net import Net
from ...pin_role import PinRole

_NAMESPACE = uuid.UUID("c218aac3-13ed-48fc-89cb-bac8ba5d909a")
_EFFECTS = "(effects (font (size 1.27 1.27)))"
_UNSPECIFIED = "unspecified"
POWER_FLAG_SHEET = "power-flags"


def identifier(key: str) -> str:
    """Stable identities link native footprints to schematic symbol instances."""
    return str(uuid.uuid5(_NAMESPACE, key))


def quoted(value: str) -> str:
    """Quote arbitrary product names and descriptions as KiCad strings."""
    return json.dumps(value, ensure_ascii=False)


@dataclass(frozen=True)
class SchematicFiles:
    root: Path
    sheets: tuple[Path, ...]
    symbol_paths: dict[str, str]


def _property(
    name: str, value: str, x: float, y: float, *, hidden: bool = False
) -> str:
    effects = (
        "(effects (font (size 1.27 1.27))" + (" (hide yes)" if hidden else "") + ")"
    )
    return f"(property {quoted(name)} {quoted(value)} (at {x:g} {y:g} 0) {effects})"


def _header(name: str, title: str, paper: str) -> str:
    return (
        f'(kicad_sch (version 20250114) (generator "chess_harness") '
        f'(uuid "{identifier(name)}") {paper} '
        f"(title_block (title {quoted(title)}))"
    )


def symbol_pins(component: BoardComponent[StrEnum]) -> tuple[tuple[str, StrEnum], ...]:
    """Expose every solder contact, including several pads of one logical pin."""
    pattern = component.definition.land_pattern
    if pattern is None:
        return tuple((str(pin), pin) for pin in component.definition.pin_type)
    return tuple((pad.number or str(pad.pin), pad.pin) for pad in pattern.contacts)


_POWER_FLAG_SYMBOL = (
    '(symbol "Board:PWR_FLAG" (power) (pin_numbers (hide yes)) '
    "(pin_names (offset 0) (hide yes)) (in_bom no) (on_board no) "
    f"{_property('Reference', '#FLG', 0, 5.08, hidden=True)} "
    f"{_property('Value', 'PWR_FLAG', 0, 2.54)} "
    '(symbol "PWR_FLAG_0_1" (polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905) '
    "(xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) (stroke (width 0) (type default)) "
    "(fill (type none)))) "
    '(symbol "PWR_FLAG_1_1" (pin power_out line (at 0 0 90) (length 0) '
    f'(name "pwr" {_EFFECTS}) (number "1" {_EFFECTS}))))'
)


def pin_types(component: BoardComponent[StrEnum]) -> dict[str, str]:
    """KiCad's electrical type for every physical pad of a component.

    Several pads of one logical pin are one contact, so only the first carries
    its role. KiCad would otherwise see an output fighting itself.
    """
    roles = component.definition.pin_roles
    types: dict[str, str] = {}
    judged: set[StrEnum] = set()
    for number, pin in symbol_pins(component):
        if not roles:
            types[number] = _UNSPECIFIED
        else:
            types[number] = PinRole.PASSIVE if pin in judged else roles[pin]
        judged.add(pin)
    return types


def _in_bom(component: BoardComponent[StrEnum]) -> str:
    """KiCad's parts-list flag, which the footprint of the same part repeats."""
    return "(in_bom no)" if component.definition.bare_copper else "(in_bom yes)"


def _symbol(component: BoardComponent[StrEnum]) -> str:
    product = component.definition.product
    height = (len(symbol_pins(component)) + 1) * 2.54
    key = product.key
    types = pin_types(component)
    pins = "\n".join(
        f"(pin {types[number]} line (at -22.86 {-index * 2.54:g} 0) (length 5.08) "
        f"(name {quoted(pin.name)} {_EFFECTS}) (number {quoted(number)} {_EFFECTS}))"
        for index, (number, pin) in enumerate(symbol_pins(component), 1)
    )
    return (
        f'(symbol "Board:{key}" (pin_names (offset 1.016)) {_in_bom(component)} (on_board yes) '
        f"{_property('Reference', 'U', 0, 2.54)} {_property('Value', product.part_number, 0, 0)} "
        f'(symbol "{key}_0_1" (rectangle (start -17.78 0) (end 22.86 {-height:g}) '
        "(stroke (width 0.254) (type default)) (fill (type background)))) "
        f'(symbol "{key}_1_1" {pins}))'
    )


@dataclass(frozen=True)
class _Pages:
    """The sheet identities and index entries of one schematic project."""

    name: str

    @property
    def root_key(self) -> str:
        return f"{self.name}/root"

    @property
    def root_id(self) -> str:
        return identifier(self.root_key)

    def sheet_id(self, sheet_name: str) -> str:
        return identifier(f"{self.name}/{sheet_name}")

    def instance(self, sheet_name: str, reference: str) -> str:
        """Bind one symbol to its reference on one sheet."""
        path = f"/{self.root_id}/{self.sheet_id(sheet_name)}"
        return (
            f'(instances (project "{self.name}" (path "{path}" '
            f"(reference {quoted(reference)}) (unit 1))))"
        )

    def index_entry(self, sheet_name: str, page: int) -> str:
        """Draw one sheet on the connection index, four to a row."""
        x, y = 20 + ((page - 1) % 4) * 95, 25 + ((page - 1) // 4) * 32
        return (
            f"(sheet (at {x} {y}) (size 75 18) (stroke (width 0.254) (type default)) "
            f'(fill (color 0 0 0 0)) (uuid "{self.sheet_id(sheet_name)}") '
            f"{_property('Sheetname', sheet_name, x, y - 2)} "
            f"{_property('Sheetfile', f'{sheet_name}.kicad_sch', x, y + 20)} "
            f'(instances (project "{self.name}" (path "/{self.root_id}" '
            f'(page "{page + 1}")))))'
        )


def _net_label(net: Net, x: float, y: float, key: str) -> str:
    """Join the pin at this position to its board-wide net."""
    return (
        f"(global_label {quoted(net.label)} (shape passive) "
        f"(at {x:g} {y:g} 0) (effects (font (size 1.016 1.016)) (justify right)) "
        f'(uuid "{identifier(key)}"))'
    )


def _power_flag_sheet(pages: _Pages, flags: Sequence[Net]) -> str:
    """State which rails are driven from outside the circuit's own parts.

    KiCad's power flag is a bare ``power_out`` pin. It tells the rule check that
    a rail fed through a connector or a passive part has a source, and it never
    reaches the netlist, the parts list or the board.
    """
    content = [
        _header(
            f"{pages.name}/{POWER_FLAG_SHEET}",
            "Rails driven through a connector or a passive part",
            f'(paper "User" 420 {max(210, len(flags) * 12.7 + 76.2):g})',
        ),
        f"(lib_symbols {_POWER_FLAG_SYMBOL})",
    ]
    for index, net in enumerate(flags, 1):
        x, y = 76.2, 25.4 + index * 12.7
        reference = f"#FLG{index:02}"
        key = f"{pages.name}/{POWER_FLAG_SHEET}/{net.label}"
        content.append(
            f'(symbol (lib_id "Board:PWR_FLAG") (at {x:g} {y:g} 0) (unit 1) '
            f'(in_bom no) (on_board no) (dnp no) (uuid "{identifier(key)}") '
            f"{_property('Reference', reference, x, y - 5.08, hidden=True)} "
            f"{_property('Value', 'PWR_FLAG', x, y - 2.54)} "
            f"{pages.instance(POWER_FLAG_SHEET, reference)})"
        )
        content.append(_net_label(net, x, y, f"{key}/net"))
    return "\n".join(content) + "\n)\n"


def _validate_power_flags[BoardNet: Net](circuit: Circuit[BoardNet]) -> None:
    flags = circuit.power_flags
    if any(type(net) is not circuit.net_type for net in flags):
        raise ValueError("power flags must use the circuit's net enum")
    if len(set(flags)) != len(flags):
        raise ValueError("each rail needs one power flag")
    for net in flags:
        if not circuit.net_members(net):
            raise ValueError(f"power flag on a net without pins: {net.label}")


def _write_symbol_library(
    directory: Path, components: Sequence[BoardComponent[StrEnum]], *, flagged: bool
) -> None:
    """Save one symbol per product, so KiCad can open and edit the schematic."""
    libraries = {
        component.definition.product.key: component for component in components
    }
    symbols = [_symbol(part) for part in libraries.values()]
    if flagged:
        symbols.append(_POWER_FLAG_SYMBOL)
    (directory / "board.kicad_sym").write_text(
        '(kicad_symbol_lib (version 20241209) (generator "chess_harness")\n'
        + "\n".join(
            symbol.replace('(symbol "Board:', '(symbol "', 1) for symbol in symbols
        )
        + "\n)\n"
    )
    (directory / "sym-lib-table").write_text(
        '(sym_lib_table (version 7) (lib (name "Board") (type "KiCad") '
        '(uri "${KIPRJMOD}/board.kicad_sym") (options "") (descr "Generated component pin maps")))\n'
    )


def write_schematic[BoardNet: Net](
    circuit: Circuit[BoardNet], directory: Path, name: str
) -> SchematicFiles:
    """Write paginated schematics, including embedded symbols and global nets.

    Twelve components per sheet reserve enough space for the largest pin count.
    No installed symbol libraries or a second wiring definition are required.
    The caller owns output staging and publication.
    """
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name):
        raise ValueError("project name must be a simple letter-led identifier")
    circuit.validate()
    _validate_power_flags(circuit)
    components: list[BoardComponent[StrEnum]] = []
    for component in circuit.components():
        if not isinstance(component, BoardComponent):
            raise ValueError("schematic needs BoardComponent instances")
        components.append(cast(BoardComponent[StrEnum], component))
    _write_symbol_library(directory, components, flagged=bool(circuit.power_flags))
    pages = _Pages(name)
    root = [
        _header(pages.root_key, "Connection index", '(paper "A3")'),
        "(lib_symbols)",
    ]
    paths: dict[str, str] = {}
    sheets: list[Path] = []
    for page, offset in enumerate(range(0, len(components), 12), 1):
        sheet_name = f"components-{page:02}"
        group = components[offset : offset + 12]
        libraries = {component.definition.product.key: component for component in group}
        row_heights = [
            max(len(symbol_pins(part)) for part in group[start : start + 3]) * 2.54
            + 25.4
            for start in range(0, len(group), 3)
        ]
        row_y = [25.4 + sum(row_heights[:index]) for index in range(len(row_heights))]
        height = max(210, row_y[-1] + row_heights[-1] + 50.8)
        content = [
            _header(
                f"{name}/{sheet_name}",
                f"Components {page}: {group[0].reference} to {group[-1].reference}",
                f'(paper "User" 420 {height:g})',
            ),
            "(lib_symbols "
            + "\n".join(_symbol(part) for part in libraries.values())
            + ")",
        ]
        for index, component in enumerate(group):
            x, y = 76.2 + (index % 3) * 127, row_y[index // 3]
            product = component.definition.product
            symbol_id = identifier(f"{name}/component/{component.reference}")
            paths[component.reference] = (
                f"/{pages.root_id}/{pages.sheet_id(sheet_name)}/{symbol_id}"
            )
            properties = " ".join(
                _property(field, value, x, y - 5.08 + number * 2.54, hidden=number > 1)
                for number, (field, value) in enumerate(
                    (
                        ("Reference", component.reference),
                        ("Value", product.part_number),
                        ("Footprint", product.key),
                        ("Datasheet", product.datasheet),
                        ("Description", component.purpose),
                    )
                )
            )
            content.append(
                f'(symbol (lib_id "Board:{product.key}") (at {x:g} {y:g} 0) (unit 1) '
                f'{_in_bom(component)} (on_board yes) (dnp no) (uuid "{symbol_id}") {properties} '
                f"{pages.instance(sheet_name, component.reference)})"
            )
            for number, (physical_pin, pin) in enumerate(symbol_pins(component), 1):
                connection = component.pins[pin]
                px, py = x - 22.86, y + number * 2.54
                key = f"{name}/{component.reference}/{physical_pin}"
                if isinstance(connection, NetConnection):
                    content.append(_net_label(connection.net, px, py, f"{key}/net"))
                else:
                    content.append(
                        f'(no_connect (at {px:g} {py:g}) (uuid "{identifier(key + "/nc")}"))'
                    )
        path = directory / f"{sheet_name}.kicad_sch"
        path.write_text("\n".join(content) + "\n)\n")
        sheets.append(path)
        root.append(pages.index_entry(sheet_name, page))
    if circuit.power_flags:
        path = directory / f"{POWER_FLAG_SHEET}.kicad_sch"
        path.write_text(_power_flag_sheet(pages, circuit.power_flags))
        root.append(pages.index_entry(POWER_FLAG_SHEET, len(sheets) + 1))
        sheets.append(path)
    root.append('(sheet_instances (path "/" (page "1")))')
    root_path = directory / f"{name}.kicad_sch"
    root_path.write_text("\n".join(root) + "\n)\n")
    return SchematicFiles(root_path, tuple(sheets), paths)
