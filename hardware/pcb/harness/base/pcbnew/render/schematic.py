"""Self-contained connection schematics derived solely from component pin maps.

Symbols expose named package terminals with the electrical roles their component
declares. A component without roles keeps unspecified pins, which KiCad reports:
inventing electrical semantics here would make the rule check pass for nothing.
"""

from __future__ import annotations

import json
import re
import textwrap
import uuid
from collections import Counter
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
from ...schematic_sheet import SchematicSheet
from ..stackup import BoardIdentity

_NAMESPACE = uuid.UUID("c218aac3-13ed-48fc-89cb-bac8ba5d909a")
_EFFECTS = "(effects (font (size 1.27 1.27)))"
_UNSPECIFIED = "unspecified"
POWER_FLAG_SHEET = "power-flags"
POWER_FLAG_TITLE = "Rails driven through a connector or a passive part"
# Without declared pages, this many parts leave room for the largest pin count.
_PARTS_ON_A_PAGE = 12
_COLUMNS = 3
_PIN_PITCH_MM = 2.54
# Above the drawn box of a part: its reference, part number, value and purpose.
_HEADER_MM = 4 * _PIN_PITCH_MM
# Characters of the index that fit beside each other in the box of a page.
_INDEX_LINE = 62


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
    name: str,
    value: str,
    at: tuple[float, float],
    *,
    hidden: bool = False,
    justify: str = "",
) -> str:
    effects = (
        "(effects (font (size 1.27 1.27))"
        + (f" (justify {justify})" if justify else "")
        + (" (hide yes)" if hidden else "")
        + ")"
    )
    return f"(property {quoted(name)} {quoted(value)} (at {at[0]:g} {at[1]:g} 0) {effects})"


def _text(value: str, x: float, y: float, key: str, justify: str = "") -> str:
    """Words on a page that belong to no field of a part, so KiCad compares them with
    nothing on the board."""
    placed = f" (justify {justify})" if justify else ""
    return (
        f"(text {quoted(value)} (exclude_from_sim no) (at {x:g} {y:g} 0) "
        f'(effects (font (size 1.27 1.27)){placed}) (uuid "{identifier(key)}"))'
    )


def _header(name: str, title: str, paper: str, identity: BoardIdentity | None) -> str:
    issue = (
        f" (date {quoted(identity.date)}) (rev {quoted(identity.revision)})"
        f" (company {quoted(identity.name)})"
        if identity is not None
        else ""
    )
    return (
        f'(kicad_sch (version 20250114) (generator "chess_harness") '
        f'(uuid "{identifier(name)}") {paper} '
        f"(title_block (title {quoted(title)}){issue})"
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
    f"{_property('Reference', '#FLG', (0, 5.08), hidden=True)} "
    f"{_property('Value', 'PWR_FLAG', (0, 2.54))} "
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
        f"{_property('Reference', 'U', (0, 2.54))} {_property('Value', product.part_number, (0, 0))} "
        f'(symbol "{key}_0_1" (rectangle (start -17.78 0) (end 22.86 {-height:g}) '
        "(stroke (width 0.254) (type default)) (fill (type background)))) "
        f'(symbol "{key}_1_1" {pins}))'
    )


@dataclass(frozen=True)
class _Pages:
    """The sheet identities and index entries of one schematic project."""

    name: str
    identity: BoardIdentity | None

    @property
    def root_key(self) -> str:
        return f"{self.name}/root"

    @property
    def root_id(self) -> str:
        return identifier(self.root_key)

    def sheet_id(self, file_name: str) -> str:
        return identifier(f"{self.name}/{file_name}")

    def header(self, file_name: str, title: str, paper: str) -> str:
        return _header(f"{self.name}/{file_name}", title, paper, self.identity)

    def instance(self, file_name: str, reference: str) -> str:
        """Bind one symbol to its reference on one sheet."""
        path = f"/{self.root_id}/{self.sheet_id(file_name)}"
        return (
            f'(instances (project "{self.name}" (path "{path}" '
            f"(reference {quoted(reference)}) (unit 1))))"
        )

    def index_entry(
        self, file_name: str, title: str, contents: Sequence[str], page: int
    ) -> str:
        """Draw one sheet on the connection index, four to a row, with what it holds."""
        x, y = 20 + ((page - 1) % 4) * 95, 25 + ((page - 1) // 4) * 32
        parts = "\n".join(textwrap.wrap(", ".join(contents), _INDEX_LINE))
        return (
            f"(sheet (at {x} {y}) (size 75 18) (stroke (width 0.254) (type default)) "
            f'(fill (color 0 0 0 0)) (uuid "{self.sheet_id(file_name)}") '
            f"{_property('Sheetname', title, (x, y - 2), justify='left')} "
            f"{_property('Sheetfile', f'{file_name}.kicad_sch', (x, y + 20), justify='left')} "
            f'(instances (project "{self.name}" (path "/{self.root_id}" '
            f'(page "{page + 1}")))))'
            + _text(parts, x + 2, y + 2, f"{self.name}/{file_name}/parts", "left top")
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
        pages.header(
            POWER_FLAG_SHEET,
            POWER_FLAG_TITLE,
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
            f"{_property('Reference', reference, (x, y - 5.08), hidden=True)} "
            f"{_property('Value', 'PWR_FLAG', (x, y - 2.54))} "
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


def _declared_pages[BoardNet: Net](
    circuit: Circuit[BoardNet], references: Sequence[str]
) -> tuple[SchematicSheet, ...]:
    """The pages that the board's author chose, else the parts by reference."""
    if not circuit.sheets:
        starts = range(0, len(references), _PARTS_ON_A_PAGE)
        groups = [tuple(references[at : at + _PARTS_ON_A_PAGE]) for at in starts]
        return tuple(
            SchematicSheet(f"Components {page}: {group[0]} to {group[-1]}", group)
            for page, group in enumerate(groups, 1)
        )
    placed = Counter(name for page in circuit.sheets for name in page.references)
    wrong = {name for name in references if placed.pop(name, 0) != 1} | set(placed)
    if wrong:
        raise ValueError(f"each part needs one page: {', '.join(sorted(wrong))}")
    if len({page.title for page in circuit.sheets}) != len(circuit.sheets):
        raise ValueError("schematic pages need different titles")
    return circuit.sheets


def _component_sheet(
    pages: _Pages,
    file_name: str,
    title: str,
    group: Sequence[BoardComponent[StrEnum]],
) -> str:
    """Draw the parts of one page in rows, each pin with the name of its net."""
    libraries = {component.definition.product.key: component for component in group}
    rows = [group[at : at + _COLUMNS] for at in range(0, len(group), _COLUMNS)]
    row_y = [_HEADER_MM + _PIN_PITCH_MM * 6]
    for row in rows:
        pins = max(len(symbol_pins(part)) for part in row)
        row_y.append(row_y[-1] + pins * _PIN_PITCH_MM + 25.4)
    content = [
        pages.header(
            file_name, title, f'(paper "User" 420 {max(210, row_y[-1] + 50.8):g})'
        ),
        "(lib_symbols " + "\n".join(_symbol(part) for part in libraries.values()) + ")",
    ]
    for index, component in enumerate(group):
        x, y = 76.2 + (index % _COLUMNS) * 127, row_y[index // _COLUMNS]
        content.append(_placed_symbol(pages, file_name, component, x, y))
        for number, (physical_pin, pin) in enumerate(symbol_pins(component), 1):
            connection = component.pins[pin]
            px, py = x - 22.86, y + number * _PIN_PITCH_MM
            key = f"{pages.name}/{component.reference}/{physical_pin}"
            if isinstance(connection, NetConnection):
                content.append(_net_label(connection.net, px, py, f"{key}/net"))
            else:
                content.append(
                    f'(no_connect (at {px:g} {py:g}) (uuid "{identifier(key + "/nc")}"))'
                )
    return "\n".join(content) + "\n)\n"


def _symbol_id(pages: _Pages, reference: str) -> str:
    return identifier(f"{pages.name}/component/{reference}")


def _placed_symbol(
    pages: _Pages,
    file_name: str,
    component: BoardComponent[StrEnum],
    x: float,
    y: float,
) -> str:
    """One part with its header: what it is called, what to buy, and what it is for."""
    product, reference = component.definition.product, component.reference
    lines = [y - _HEADER_MM + number * _PIN_PITCH_MM for number in range(4)]
    properties = " ".join(
        (
            _property("Reference", reference, (x, lines[0])),
            _property("Value", product.part_number, (x, lines[1])),
            _property("Footprint", product.key, (x, y), hidden=True),
            _property("Datasheet", product.datasheet, (x, y), hidden=True),
            _property("Description", component.purpose, (x, lines[3])),
        )
    )
    symbol = (
        f'(symbol (lib_id "Board:{product.key}") (at {x:g} {y:g} 0) (unit 1) '
        f"{_in_bom(component)} (on_board yes) (dnp no) "
        f'(uuid "{_symbol_id(pages, reference)}") {properties} '
        f"{pages.instance(file_name, reference)})"
    )
    if not product.description:
        return symbol
    key = f"{pages.name}/{reference}/description"
    return f"{symbol}\n{_text(product.description, x, lines[2], key)}"


def write_schematic[BoardNet: Net](
    circuit: Circuit[BoardNet], directory: Path, name: str
) -> SchematicFiles:
    """Write paginated schematics, including embedded symbols and global nets.

    No installed symbol libraries or a second wiring definition are required.
    The caller owns output staging and publication.
    """
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", name):
        raise ValueError("project name must be a simple letter-led identifier")
    circuit.validate()
    _validate_power_flags(circuit)
    components: dict[str, BoardComponent[StrEnum]] = {}
    for component in circuit.components():
        if not isinstance(component, BoardComponent):
            raise ValueError("schematic needs BoardComponent instances")
        components[component.reference] = cast(BoardComponent[StrEnum], component)
    declared = _declared_pages(circuit, tuple(components))
    _write_symbol_library(
        directory, tuple(components.values()), flagged=bool(circuit.power_flags)
    )
    pages = _Pages(name, circuit.layout.identity)
    root = [
        _header(pages.root_key, "Connection index", '(paper "A3")', pages.identity),
        "(lib_symbols)",
    ]
    paths: dict[str, str] = {}
    sheets: list[Path] = []

    def add_page(
        file_name: str, title: str, contents: Sequence[str], text: str
    ) -> None:
        path = directory / f"{file_name}.kicad_sch"
        path.write_text(text)
        sheets.append(path)
        root.append(pages.index_entry(file_name, title, contents, len(sheets)))

    for number, page in enumerate(declared, 1):
        file_name = f"components-{number:02}"
        group = tuple(components[reference] for reference in page.references)
        add_page(
            file_name,
            page.title,
            page.references,
            _component_sheet(pages, file_name, page.title, group),
        )
        place = f"/{pages.root_id}/{pages.sheet_id(file_name)}"
        paths |= {
            reference: f"{place}/{_symbol_id(pages, reference)}"
            for reference in page.references
        }
    if circuit.power_flags:
        add_page(
            POWER_FLAG_SHEET,
            POWER_FLAG_TITLE,
            tuple(net.label for net in circuit.power_flags),
            _power_flag_sheet(pages, circuit.power_flags),
        )
    root.append('(sheet_instances (path "/" (page "1")))')
    root_path = directory / f"{name}.kicad_sch"
    root_path.write_text("\n".join(root) + "\n)\n")
    return SchematicFiles(root_path, tuple(sheets), paths)
