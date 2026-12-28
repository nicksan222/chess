"""Where the pads of the parts must be, in the coordinates of the order files.

A bought part lies where the assembler puts it: its code in the parts list names the
drawing, and the placement list says where the drawing goes. So a part that is exchanged,
turned or moved in these lists no longer meets its copper. Bare pads, which nobody buys,
lie where the board declares them.
"""

import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from itertools import product
from typing import cast

from pcb.harness.base.circuit import Circuit
from pcb.harness.base.component import BoardComponent, ComponentDefinition
from pcb.harness.base.connections import Endpoint
from pcb.harness.base.geometry import Side
from pcb.harness.base.net import Net
from pcb.harness.base.pcbnew.outline import BoardOutline
from pcb.harness.base.pcbnew.pad import Pad, PadKind, PadShape
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.render.bom import lcsc_source
from shared.components import COMPONENTS

from .excellon import Hole
from .order_files import PlacedPart
from .shapes import Box, Place, Shape


@dataclass(frozen=True)
class Land:
    """One pad of one part. ``extent`` is the rectangle around its copper."""

    reference: str
    pad: Pad[StrEnum]
    side: Side
    at: Place
    extent: Box
    hole: Hole | None

    @property
    def name(self) -> str:
        return f"{self.reference}.{self.pad.physical_number}"

    @property
    def pin(self) -> Endpoint:
        """The pin that the circuit connects. Several pads can belong to one."""
        return Endpoint(self.reference, str(self.pad.pin))


def file_place(outline: BoardOutline, point: Point) -> Place:
    """The files count from the upper left corner of the board, not from its middle."""
    return point.x_mm + outline.width_mm / 2, point.y_mm - outline.height_mm / 2


def lands[BoardNet: Net](
    circuit: Circuit[BoardNet], outline: BoardOutline, placed: tuple[PlacedPart, ...]
) -> tuple[Land, ...]:
    """Every pad of every part, the bought ones by the assembler's lists alone."""
    parts = [cast(BoardComponent[StrEnum], part) for part in circuit.components()]
    bought = {
        lcsc_source(COMPONENTS[key]).order_code: part.definition
        for part in parts
        if (key := part.definition.product.key) in COMPONENTS
    }
    return (
        *(land for part in placed for land in _assembled(part, bought)),
        *(
            land
            for part in parts
            if part.definition.product.key not in COMPONENTS
            for land in _pads(
                part.reference,
                part.definition,
                part.placement.side,
                lambda point, part=part: file_place(outline, part.drawing_point(point)),
            )
        ),
    )


def _assembled(
    part: PlacedPart, bought: dict[str, ComponentDefinition[StrEnum]]
) -> Iterator[Land]:
    """The assembler's machine turns the part as seen from its own side of the board."""
    if part.code not in bought:
        raise ValueError(f"{part.reference}: no part of the board has {part.code}")
    definition = bought[part.code]
    pattern = definition.land_pattern
    assert pattern is not None
    turn = lcsc_source(COMPONENTS[definition.product.key]).library_turn
    assert turn is not None, "the writer of positions.csv refuses such a part"
    angle = math.radians(part.rotation_degrees - turn.degrees)
    cosine, sine = math.cos(angle), math.sin(angle)
    middle, underside = pattern.middle, part.side is Side.BOTTOM
    # Lands that are drawn as seen from above the board look mirrored from below it.
    mirrored = underside and pattern.board_top_view

    def place(point: Point) -> Place:
        x_mm = point.x_mm - middle.x_mm
        y_mm = point.y_mm - middle.y_mm
        if mirrored:
            x_mm = -x_mm
        across, along = x_mm * cosine - y_mm * sine, x_mm * sine + y_mm * cosine
        return (
            part.middle[0] + (-across if underside else across),
            part.middle[1] + along,
        )

    return _pads(part.reference, definition, part.side, place)


def _pads(
    reference: str,
    definition: ComponentDefinition[StrEnum],
    side: Side,
    place: Callable[[Point], Place],
) -> Iterator[Land]:
    pattern = definition.land_pattern
    assert pattern is not None
    for pad in pattern.pads:
        hole = _hole(pad, place) if pad.kind is PadKind.THROUGH_HOLE else None
        yield Land(reference, pad, side, place(pad.center), _extent(pad, place), hole)


def _extent(pad: Pad[StrEnum], place: Callable[[Point], Place]) -> Box:
    width, height = pad.width_mm / 2, pad.height_mm / 2
    is_round = pad.shape in (PadShape.CIRCLE, PadShape.OVAL)
    radius = min(width, height) if is_round else 0.0
    corners = [
        Point(x * (width - radius), y * (height - radius))
        for x, y in product((-1, 1), repeat=2)
    ]
    around = [place(_beside(pad, corner)) for corner in (*corners, *pad.polygon)]
    return Shape(tuple(around), radius).box()


def _hole(pad: Pad[StrEnum], place: Callable[[Point], Place]) -> Hole:
    width, height = pad.hole_mm
    diameter = min(width, height)
    end = Point((width - diameter) / 2, (height - diameter) / 2)
    start = Point(-end.x_mm, -end.y_mm)
    return Hole(
        place(_beside(pad, start)), place(_beside(pad, end)), diameter, pad.plated
    )


def _beside(pad: Pad[StrEnum], point: Point) -> Point:
    """From the pad's own axes to those of the whole drawing."""
    return Point(pad.center.x_mm + point.x_mm, pad.center.y_mm + point.y_mm)
