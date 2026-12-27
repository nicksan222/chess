"""Every supply has its plane, and every part stands over the plane that feeds it."""

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.placement import board_point
from pcb.board.tests.reading import placed_parts
from pcb.harness import CopperLayer
from pcb.harness.base.pcbnew.layout import Plane

BOARD = Board()
INNER = (
    CopperLayer.INNER_1,
    CopperLayer.INNER_2,
    CopperLayer.INNER_3,
    CopperLayer.INNER_4,
)


def on_layer(layer: CopperLayer) -> dict[BoardNet, Plane[BoardNet]]:
    return {plane.net: plane for plane in BOARD.layout.planes if plane.layer is layer}


def rows(plane: Plane[BoardNet]) -> tuple[float, float]:
    """The front and the rear edge of a plane that goes across the board."""
    assert plane.polygon is not None
    heights = [corner.y_mm for corner in plane.polygon]
    return min(heights), max(heights)


def test_the_inner_layers_carry_the_nets_of_the_data_sheet() -> None:
    assert [set(on_layer(layer)) for layer in INNER] == [
        {BoardNet.GROUND},
        {BoardNet.FIVE_VOLTS, BoardNet.LED_5V},
        {BoardNet.THREE_VOLTS_THREE},
        {BoardNet.GROUND},
    ]


def test_the_supply_layer_is_split_in_front_of_the_squares() -> None:
    supplies = on_layer(CopperLayer.INNER_2)
    front, rear = supplies[BoardNet.FIVE_VOLTS], supplies[BoardNet.LED_5V]
    assert rows(front)[1] == board_point(0, -145.25).y_mm
    assert rows(rear)[0] == board_point(0, -144.75).y_mm


def test_every_led_stands_over_the_plane_that_feeds_it() -> None:
    first, last = rows(on_layer(CopperLayer.INNER_2)[BoardNet.LED_5V])
    leds = [part for part in placed_parts(BOARD) if part in BOARD.leds.values()]
    assert len(leds) == 64
    assert all(first + 5 < led.placement.y_mm < last - 5 for led in leds)
