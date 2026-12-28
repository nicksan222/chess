"""Place parts in the coordinates that the shared dimensions use.

Those have their origin at the centre of the playing area. The harness measures from
the centre of the PCB, which lies lower because the board also carries the strip.
"""

from collections.abc import Callable

from pcb.board.nets import BoardNet
from pcb.harness import Circuit, Placement, Point, Side
from pcb.harness.base.component import RegisteredComponent
from shared import dimensions
from shared.electronics.references import ComponentReference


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
    reference: ComponentReference,
    **connections: object,
) -> Part:
    """Place a part where the shared contract puts its reference."""
    place = dimensions.STRIP_PLACEMENTS[reference]
    return circuit.place(
        constructor,
        reference=reference.value,
        placement=board_placement(
            place.x_mm,
            place.y_mm,
            place.rotation_degrees,
            Side.BOTTOM if place.bottom else Side.TOP,
        ),
        **connections,
    )
