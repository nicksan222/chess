"""Place parts in the coordinates that the shared dimensions use.

Those have their origin at the centre of the playing area. The harness measures from
the centre of the PCB, which lies lower because the board also carries the strip.
"""

from collections.abc import Callable

from pcb.board.nets import BoardNet
from pcb.harness import Circuit, Placement, Point, Side
from pcb.harness.base.component import RegisteredComponent
from shared import dimensions


def board_point(x_mm: float, y_mm: float) -> Point:
    return Point(x_mm, y_mm - dimensions.PCB_CENTER_OFFSET_Y_MM)


def board_placement(
    x_mm: float, y_mm: float, rotation_degrees: float = 0, side: Side = Side.TOP
) -> Placement:
    centre = board_point(x_mm, y_mm)
    return Placement(centre.x_mm, centre.y_mm, rotation_degrees, side)


def place_on_strip[Part: RegisteredComponent](
    circuit: Circuit[BoardNet],
    constructor: Callable[..., Part],
    reference: str,
    **connections: object,
) -> Part:
    """Place a part where the shared strip table puts its reference."""
    strip = dimensions.PCB_STRIP_PLACEMENTS[reference]
    return circuit.place(
        constructor,
        reference=reference,
        placement=board_placement(
            *strip.centre_mm,
            strip.rotation_degrees,
            Side.BOTTOM if strip.bottom else Side.TOP,
        ),
        **connections,
    )
