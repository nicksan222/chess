"""The order in which one board is put together, and the way of every part to its seat.

This is the assembly order of the data sheet. Every step moves one bundle of parts, already
joined, onto the group of parts that stands there. The way is given as offsets from the
seat. Taking the board apart is the same way backwards, so the last step comes first: the
memory card always leaves before the circuit board does.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass

from cad.components.electronics import references as names
from cad.harness.base.path import Offset
from shared import dimensions as d

# Higher than anything stands in the case, so a part starts free of it.
_FROM_ABOVE: tuple[Offset, ...] = ((0.0, 0.0, 45.0),)
_FROM_BELOW: tuple[Offset, ...] = ((0.0, 0.0, -45.0),)
# From below, clear of the pins, and then onto them. They point to the left, and their free
# ends are at most 6.3 mm long.
RIBBON_FREE_MM = 7.0
_ONTO_THE_PINS: tuple[Offset, ...] = (
    (-RIBBON_FREE_MM, 0.0, -45.0),
    (-RIBBON_FREE_MM, 0.0, 0.0),
)
# The body of the rocker and its frame, and the plug with its cable.
_FROM_THE_FRONT: tuple[Offset, ...] = ((0.0, -45.0, 0.0),)
# The card must not rub along the wall of its pocket.
_CARD_FREE_MM = 0.1


@dataclass(frozen=True, slots=True)
class Bundle:
    """Parts that move together, given by the beginning of their object names."""

    name: str
    begins: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Step:
    """One bundle and the group it is put onto; from then on it belongs to that group."""

    bundle: Bundle
    onto: str
    way: tuple[Offset, ...]


# The threaded inserts are melted into the case before anything else happens.
CASE = Bundle(
    "case",
    (
        "Printable_Board_Case",
        "Board_Insert",
        "Screen_Insert",
        "Plate_Insert",
        "Hatch_Insert",
    ),
)
PLATE = Bundle("plate", ("Printable_Tile_Plate",))
CIRCUIT_BOARD = Bundle("circuit board", ("PCB_",))
SCREEN = Bundle("screen", (names.DISPLAY_MODULE, names.RIBBON_PLUG_AT_SCREEN))
CARD = Bundle("memory card", (f"{names.HOST_BOARD}_card",))


def card_way(model: d.PiModel = d.PI_REFERENCE_MODEL) -> tuple[Offset, ...]:
    """Up through the hatch, then along the pocket into the socket of the Pi."""
    card = d.pi_on_board_rect(model.card, model)
    out = d.CASE_HATCH_OPENING_MM.x1 - card.x1 - _CARD_FREE_MM
    return ((out, 0.0, -45.0), (out, 0.0, 0.0))


def assembly_steps(model: d.PiModel = d.PI_REFERENCE_MODEL) -> tuple[Step, ...]:
    """Every step for a board with one Pi model; three groups grow and end in the case."""
    return (
        # 1. Case and plate on their own.
        Step(Bundle("feet", ("Rubber_Foot",)), "case", _FROM_BELOW),
        Step(Bundle("rocker", (names.POWER_SWITCH,)), "case", _FROM_THE_FRONT),
        Step(Bundle("diffusers", ("LED_Diffuser",)), "plate", _FROM_BELOW),
        # 2. The circuit board with the Pi, still without its card.
        Step(
            Bundle("ribbon", (names.DISPLAY_RIBBON,)), "circuit board", _ONTO_THE_PINS
        ),
        Step(Bundle("Pi spacers", ("Pi_Spacer",)), "circuit board", _FROM_BELOW),
        Step(Bundle("upper Pi screws", ("Pi_Upper",)), "circuit board", _FROM_ABOVE),
        Step(Bundle("Pi", (names.HOST_BOARD,)), "circuit board", _FROM_BELOW),
        Step(Bundle("lower Pi screws", ("Pi_Lower",)), "circuit board", _FROM_BELOW),
        # 3. The lead of the rocker hangs in its bay when the circuit board comes down.
        Step(
            Bundle("rocker lead", (f"{names.POWER_SWITCH}_Lead",)), "case", _FROM_ABOVE
        ),
        Step(CIRCUIT_BOARD, "case", _FROM_ABOVE),
        Step(
            Bundle("board screws", ("Board_Screw", "Board_Washer")), "case", _FROM_ABOVE
        ),
        # 4. The screen, with the other plug of the ribbon already on its pins.
        Step(SCREEN, "case", _FROM_ABOVE),
        Step(Bundle("screen screws", ("Screen_Screw",)), "case", _FROM_ABOVE),
        # 5. The plate.
        Step(PLATE, "case", _FROM_ABOVE),
        Step(Bundle("plate screws", ("Plate_Screw",)), "case", _FROM_ABOVE),
        # 6. The card last, then the cover that hides it.
        Step(CARD, "case", card_way(model)),
        Step(Bundle("hatch cover", ("Printable_Hatch_Cover",)), "case", _FROM_BELOW),
        Step(Bundle("hatch screws", ("Hatch_Screw",)), "case", _FROM_BELOW),
        Step(Bundle("power plug", (names.POWER_PLUG,)), "case", _FROM_THE_FRONT),
    )


@dataclass(frozen=True, slots=True)
class Move:
    """One step with the names of the bundles that move and of those already there."""

    step: Step
    moving: frozenset[str]
    standing: frozenset[str]


def moves(steps: Iterable[Step]) -> Iterator[Move]:
    """Follow which bundles have grown together before each step."""
    groups: dict[str, frozenset[str]] = {}
    for step in steps:
        name = step.bundle.name
        moving = groups.pop(name, frozenset({name}))
        standing = groups.get(step.onto, frozenset({step.onto}))
        yield Move(step, moving, standing)
        groups[step.onto] = standing | moving


def bundle_of(object_name: str) -> str:
    """The bundle an object belongs to; the longest matching beginning decides."""
    found = [
        (len(begin), bundle.name)
        for bundle in (CASE, *(step.bundle for step in assembly_steps()))
        for begin in bundle.begins
        if object_name.startswith(begin)
    ]
    if not found:
        raise ValueError(f"No assembly step moves {object_name}")
    return max(found)[1]
