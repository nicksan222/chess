"""Where the pads of the parts must be, in the coordinates of the order files.

A bought part lies where the assembler puts it: its part number names the drawing, and the
placement list says where the drawing goes. So a part that is turned, moved or put on the
other side in this list no longer meets its copper. Bare pads, which nobody buys, lie where
the board declares them.
"""

import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from typing import cast

from pcb.harness.base.circuit import Circuit
from pcb.harness.base.component import BoardComponent, ComponentDefinition
from pcb.harness.base.connections import Endpoint
from pcb.harness.base.geometry import Side
from pcb.harness.base.net import Net
from pcb.harness.base.pcbnew.land_pattern import LandPattern
from pcb.harness.base.pcbnew.outline import BoardOutline
from pcb.harness.base.pcbnew.pad import Pad, PadKind, PadShape
from pcb.harness.base.pcbnew.point import Point
from shared.components import COMPONENTS

from .excellon import Hole
from .order_files import PlacedPart
from .shapes import Place, Shape


@dataclass(frozen=True)
class Land:
    """One pad of one part, with the shapes that its copper is joined from.

    ``paste`` holds the place and the shapes of every opening in the stencil.
    """

    reference: str
    pad: Pad[StrEnum]
    side: Side
    at: Place
    shapes: tuple[Shape, ...]
    hole: Hole | None
    paste: tuple[tuple[Place, tuple[Shape, ...]], ...]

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
        part.definition.product.part_number: part.definition
        for part in parts
        if part.definition.product.key in COMPONENTS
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
    """Turn the part over if it goes underneath, then turn and move it as the list says."""
    if part.part_number not in bought:
        raise ValueError(f"{part.reference}: the board has no {part.part_number}")
    definition = bought[part.part_number]
    pattern = definition.land_pattern
    assert pattern is not None
    middle, underside = _middle_of_pads(pattern), part.side is Side.BOTTOM
    # A part is turned over from top to bottom. Lands that are drawn as seen from above the
    # board show the part from its back, so they are mirrored from left to right as well.
    across = -1 if underside and pattern.board_top_view else 1
    along = -1 if underside else 1
    angle = math.radians(part.rotation_degrees)
    cosine, sine = math.cos(angle), math.sin(angle)

    def place(point: Point) -> Place:
        x_mm = across * (point.x_mm - middle[0])
        y_mm = along * (point.y_mm - middle[1])
        return (
            part.middle[0] + x_mm * cosine - y_mm * sine,
            part.middle[1] + x_mm * sine + y_mm * cosine,
        )

    return _pads(part.reference, definition, part.side, place)


def _middle_of_pads(pattern: LandPattern[StrEnum]) -> Place:
    """The point that the list gives for a part, in the axes of its drawing.

    The exporter has its own way to find it. A mistake there puts the part beside its copper.
    """
    centres = [pad.center for pad in pattern.pads if pad.plated]
    across = [centre.x_mm for centre in centres]
    along = [centre.y_mm for centre in centres]
    return (min(across) + max(across)) / 2, (min(along) + max(along)) / 2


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
        at, shapes = place(pad.center), _shapes(pad, place)
        openings = [
            (
                place(_beside(pad, opening.center)),
                (Shape(_places(pad, opening.corners, place), filled=True),),
            )
            for opening in pad.paste_openings
        ]
        has_paste = pad.paste and hole is None
        paste = tuple(openings or [(at, shapes)]) if has_paste else ()
        yield Land(reference, pad, side, at, shapes, hole, paste)


def _places(
    pad: Pad[StrEnum], points: tuple[Point, ...], place: Callable[[Point], Place]
) -> tuple[Place, ...]:
    """Where the points of a pad lie, which are measured from its centre."""
    return tuple(place(_beside(pad, point)) for point in points)


def _shapes(pad: Pad[StrEnum], place: Callable[[Point], Place]) -> tuple[Shape, ...]:
    """The rectangle or round land, and the area that a custom pad joins to it."""
    width, height = pad.width_mm / 2, pad.height_mm / 2
    is_round = pad.shape in (PadShape.CIRCLE, PadShape.OVAL)
    radius = min(width, height) if is_round else 0.0
    x, y = width - radius, height - radius
    corners = (Point(-x, -y), Point(x, -y), Point(x, y), Point(-x, y))
    return tuple(
        Shape(_places(pad, around, place), radius, filled=True)
        for around in (corners, pad.polygon)
        if around
    )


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
