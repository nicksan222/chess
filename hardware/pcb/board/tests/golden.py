"""The composed board as plain text, for comparing two versions of its source.

One line states one fact, so two versions can be compared with ``diff``:

    PYTHONPATH=hardware python3 -m pcb.board.tests.golden

Nets appear by label, not by enum member name. Lengths are rounded to KiCad's own
resolution of one nanometre. A field at its default is left out, so a new optional
field in the harness does not count as a change to this board. `board_defaults` lists
the defaults that this hides.
"""

import sys
from collections.abc import Iterable, Iterator
from dataclasses import fields, is_dataclass
from enum import Enum, StrEnum
from hashlib import sha256
from typing import cast

from pcb.board.board import Board
from pcb.board.wiring import routing_plan
from pcb.harness import BoardComponent, Circuit, Net, RoutingPlan
from pcb.harness.base.pcbnew.layout import BoardLayout

KICAD_DECIMALS = 6


def describe(value: object) -> str:
    """Spell out one declared value; refuse a type without a stable text form."""
    if isinstance(value, Enum):
        return str(cast(object, value.value))
    if value is None or isinstance(value, (str, bool)):
        return repr(value)
    if isinstance(value, (int, float)):
        # Adding zero turns -0.0 into 0.0, which is the same place on the board.
        return str(round(float(value), KICAD_DECIMALS) + 0.0)
    if isinstance(value, tuple):
        return f"({', '.join(map(describe, cast(tuple[object, ...], value)))})"
    if is_dataclass(value) and not isinstance(value, type):
        chosen = (
            f"{field.name}={describe(content)}"
            for field in fields(value)
            if (content := cast(object, getattr(value, field.name))) != field.default
        )
        return f"{type(value).__name__}({', '.join(chosen)})"
    raise ValueError(f"no stable text for {type(value).__name__}")


def omitted_defaults(value: object) -> Iterator[tuple[str, str]]:
    """Each field that `describe` leaves out, with the default that it stands for."""
    if isinstance(value, tuple):
        for item in cast(tuple[object, ...], value):
            yield from omitted_defaults(item)
    elif is_dataclass(value) and not isinstance(value, type):
        for field in fields(value):
            content = cast(object, getattr(value, field.name))
            if content == field.default:
                yield f"{type(value).__name__}.{field.name}", describe(content)
            else:
                yield from omitted_defaults(content)


def component_facts[BoardNet: Net](circuit: Circuit[BoardNet]) -> Iterator[str]:
    """Each part's identity and placement, then what every pin joins."""
    for placed in circuit.components():
        part = cast(BoardComponent[StrEnum], placed)
        yield (
            f"{part.reference} {part.definition.product.key} "
            f"{describe(part.placement)} {part.purpose!r}"
        )
        for endpoint, connection in part.pin_connections():
            yield f"{endpoint.reference}/{endpoint.pin} {describe(connection)}"


def named_part_facts(board: Board) -> Iterator[str]:
    """The names under which routing, tests and CAD select single parts."""
    for name, value in sorted(cast(dict[str, object], vars(board)).items()):
        if name.startswith("_"):
            continue
        if isinstance(value, BoardComponent):
            yield f"{name} {cast(BoardComponent[StrEnum], value).reference}"
        elif isinstance(value, dict):
            for key, part in cast(dict[str, BoardComponent[StrEnum]], value).items():
                yield f"{name}[{key}] {part.reference}"


def layout_facts[BoardNet: Net](layout: BoardLayout[BoardNet]) -> Iterator[str]:
    """Every physical feature that belongs to no component."""
    for field in fields(layout):
        content = cast(object, getattr(layout, field.name))
        if isinstance(content, tuple):
            for item in cast(tuple[object, ...], content):
                yield f"{field.name} {describe(item)}"
        elif content != field.default:
            yield f"{field.name} {describe(content)}"


def routing_facts(plan: RoutingPlan) -> Iterator[str]:
    """Every copper choice, in the order in which the router applies it."""
    yield f"root {plan.root_reference}"
    yield f"power nets {describe(plan.power_nets)}"
    yield f"power exclusions {describe(plan.power_exclusions)}"
    for number, stage in enumerate(plan.stages, 1):
        for kind, items in (
            ("path", stage.paths),
            ("via", stage.vias),
            ("link", stage.links),
            ("net", stage.nets),
        ):
            for item in items:
                yield f"stage {number} {kind} {describe(item)}"


def board_facts(board: Board) -> dict[str, tuple[str, ...]]:
    """Group the facts by subject, so a difference already says where to look."""
    return {
        "nets": tuple(net.label for net in board.net_type),
        "components": tuple(component_facts(board)),
        "named parts": tuple(named_part_facts(board)),
        "outline and rules": (
            describe(board.outline),
            describe(board.design_rules),
            *board.fabrication_pending,
        ),
        "layout": tuple(layout_facts(board.layout)),
        "routing": tuple(routing_facts(routing_plan(board))),
    }


def board_defaults(board: Board) -> dict[str, str]:
    """The harness defaults that the facts of this board rely on."""
    parts = tuple(
        (part.placement, *(connection for _, connection in part.pin_connections()))
        for part in cast(tuple[BoardComponent[StrEnum], ...], board.components())
    )
    declared = (
        parts,
        board.outline,
        board.design_rules,
        board.layout,
        routing_plan(board),
    )
    return dict(omitted_defaults(declared))


def digest(facts: Iterable[str]) -> str:
    return sha256("\n".join(facts).encode()).hexdigest()


if __name__ == "__main__":
    for title, lines in board_facts(Board()).items():
        sys.stdout.write("\n".join((f"# {title}", *lines, "")))
