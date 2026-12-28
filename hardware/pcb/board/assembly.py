"""Where every part sits on the board, readable by Blender's Python 3.11.

The board generator writes this snapshot beside the checked KiCad model. It is derived
data, never an editable source, and needs neither the circuit nor KiCad to be read.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path
from typing import TYPE_CHECKING, cast

from shared import dimensions
from shared.dimensions.shapes import Span

if TYPE_CHECKING:
    from enum import StrEnum

    from pcb.board.board import Board
    from pcb.harness import BoardComponent


# Edges along X and Y of the product and Z from the board's underside.
Box = tuple[Span, Span, Span]


@dataclass(frozen=True)
class PcbPart:
    reference: str
    value: str
    body_mm: tuple[float, float, float]
    position_mm: tuple[float, float]
    rotation_degrees: float
    bottom: bool
    # The space that the 3D model of the part takes, its pins included.
    drawn_mm: Box

    def __post_init__(self) -> None:
        if (
            not self.reference
            or not self.value
            or len(self.body_mm) != 3
            or len(self.position_mm) != 2
        ):
            raise ValueError("PCB snapshot requires identified bodies and placements")
        if (
            not all(
                math.isfinite(v)
                for v in (*self.body_mm, *self.position_mm, self.rotation_degrees)
            )
            or min(self.body_mm) <= 0
        ):
            raise ValueError("PCB snapshot dimensions must be finite and positive")
        if not all(-math.inf < low < high < math.inf for low, high in self.drawn_mm):
            raise ValueError("PCB snapshot needs a drawn body, low edges first")


@dataclass(frozen=True)
class PcbSnapshot:
    parts: tuple[PcbPart, ...]
    sensors: dict[str, str]
    leds: dict[str, str]
    host_header: str

    def __post_init__(self) -> None:
        names = {part.reference for part in self.parts}
        if not names or len(names) != len(self.parts):
            raise ValueError("PCB snapshot references must be nonempty and unique")
        grouped = {
            *self.sensors.values(),
            *self.leds.values(),
            self.host_header,
        }
        if grouped - names:
            raise ValueError("PCB snapshot groups contain unknown references")

    @classmethod
    def current(cls) -> PcbSnapshot:
        # This runs only in the host Python, never in Blender's Python 3.11.

        from pcb.board.board import Board

        return cls.from_board(Board())

    @classmethod
    def from_board(cls, board: Board) -> PcbSnapshot:
        placed = cast("tuple[BoardComponent[StrEnum], ...]", board.components())
        return cls(
            tuple(_part(part) for part in placed),
            {name: part.reference for name, part in board.sensors.items()},
            {name: part.reference for name, part in board.leds.items()},
            board.host_header.reference,
        )

    def write(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), indent=2) + "\n")

    @classmethod
    def read(cls, path: Path) -> PcbSnapshot:
        data = cast(dict[str, object], json.loads(path.read_text()))
        parts = tuple(
            PcbPart(
                cast(str, part["reference"]),
                cast(str, part["value"]),
                cast(
                    tuple[float, float, float],
                    tuple(cast(list[float], part["body_mm"])),
                ),
                cast(
                    tuple[float, float], tuple(cast(list[float], part["position_mm"]))
                ),
                cast(float, part["rotation_degrees"]),
                cast(bool, part["bottom"]),
                cast(Box, tuple(map(tuple, cast(list[list[float]], part["drawn_mm"])))),
            )
            for part in cast(list[dict[str, object]], data["parts"])
        )
        return cls(
            parts,
            cast(dict[str, str], data["sensors"]),
            cast(dict[str, str], data["leds"]),
            cast(str, data["host_header"]),
        )


def _part(part: BoardComponent[StrEnum]) -> PcbPart:
    """One placed part in the coordinates of the whole product."""
    from pcb.harness import Side

    definition, placement = part.definition, part.placement
    offset_y_mm = dimensions.PCB_CENTER_OFFSET_Y_MM
    return PcbPart(
        reference=part.reference,
        value=definition.product.part_number,
        body_mm=definition.product.body_mm,
        position_mm=(placement.x_mm, placement.y_mm + offset_y_mm),
        rotation_degrees=placement.rotation_degrees,
        bottom=placement.side is Side.BOTTOM,
        drawn_mm=_drawn_box(part),
    )


def _drawn_box(part: BoardComponent[StrEnum]) -> Box:
    """The edges around all solids of the part's 3D model, where it is mounted."""
    from pcb.harness import Side

    bottom = part.placement.side is Side.BOTTOM
    corners: list[tuple[float, float, float]] = []
    for solid in part.definition.drawn_model.solids:
        for signs in product((-0.5, 0.5), repeat=3):
            x_mm, y_mm, z_mm = (
                centre + sign * size
                for centre, sign, size in zip(
                    solid.center_mm, signs, solid.size_mm, strict=True
                )
            )
            place = part.local_point(x_mm, y_mm)
            corners.append(
                (
                    place.x_mm,
                    place.y_mm + dimensions.PCB_CENTER_OFFSET_Y_MM,
                    -z_mm if bottom else dimensions.PCB_THICKNESS_MM + z_mm,
                )
            )
    along_x, along_y, along_z = zip(*corners, strict=True)
    return (
        (min(along_x), max(along_x)),
        (min(along_y), max(along_y)),
        (min(along_z), max(along_z)),
    )
