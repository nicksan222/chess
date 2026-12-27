"""The published pictures of the board: what each one shows and from where.

Plain data, so a test can hold it against the assembly. The camera finds its own distance.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from cad.board.assembly_order import assembly_steps
from cad.harness.base.path import Offset

_WIDE = (1800, 1350)
_TALL = (1500, 1800)
# From the front right, high enough to look into the case.
_FRONT = (0.45, -1.0, 0.95)


@dataclass(frozen=True, slots=True)
class View:
    """One picture; `towards_camera` is a direction, in a studio that may be turned over."""

    name: str
    towards_camera: Offset
    size_px: tuple[int, int] = _WIDE
    turned_over: bool = False
    # The bundles in the picture; none stands for the whole board.
    only: tuple[str, ...] = ()
    # How far each bundle is lifted off its seat.
    lifts: Mapping[str, float] = field(default_factory=dict[str, float])

    @property
    def file_name(self) -> str:
        return f"{self.name}.png"


# The layers of the board, pulled apart along the way they are put together.
_LAYER_LIFTS = {
    "hatch screws": -75.0,
    "hatch cover": -55.0,
    "screen screws": -45.0,
    "display cable": 90.0,
    "Pi": 90.0,
    "Pi spacers": 90.0,
    "lower Pi screws": 90.0,
    "upper Pi screws": 90.0,
    "memory card": 90.0,
    "circuit board": 90.0,
    "board screws": 125.0,
    "shims": 150.0,
    "screen": 175.0,
    "plate": 230.0,
    "diffusers": 230.0,
    "plate screws": 260.0,
}

FINISHED = View("board-assembly-finished", _FRONT)

VIEWS = (
    FINISHED,
    View("board-assembly-open", (0.55, -1.0, 0.62), size_px=_TALL, lifts=_LAYER_LIFTS),
    View("board-assembly-below", _FRONT, turned_over=True),
    View("board-case", _FRONT, only=("case",)),
    View("tile-plate", _FRONT, only=("plate",)),
    View("tile-plate-underside", _FRONT, only=("plate",), turned_over=True),
    View("hatch-cover", _FRONT, only=("hatch cover",)),
)


def shown(view: View) -> frozenset[str]:
    """The bundles in one picture."""
    every = {"case", *(step.bundle.name for step in assembly_steps())}
    return frozenset(view.only or every)
