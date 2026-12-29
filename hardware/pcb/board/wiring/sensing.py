"""Copper of the Hall sensor outputs and of the I2C bus that reads their expanders.

All eight banks have the same pattern. The bus passes under the middle of the expander,
and each half of the bank has four lines. Seen from above, the right half:

              +----------- top ------------------ upper sensor, far from the expander
              |  +-------- top ------------------ upper sensor, near it
    far  -----+  |
    near --------+
    far  --via-----+
    near --via--+  |
                |  +------ underside ------ via - lower sensor, far
                +--------- underside ------ via - lower sensor, near

The lower sensors stand behind a row of LEDs whose links fill the top, so their lines pass
it on the underside. No two lines of a bank cross on the same side. The left half is the
same, except that there the pins of the lower sensors are the upper ones.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from pcb.board.design_rules import BUS_TRACK_MM, standard_via
from pcb.board.nets import BoardNet
from pcb.board.placement import board_point
from pcb.board.wiring.copper import joined
from pcb.board.wiring.strip import (
    PLAYING_AREA_FRONT_Y_MM,
    SCL_COLUMN_X_MM,
    SDA_COLUMN_X_MM,
)
from pcb.components.gpio_expanders.gpio_expander_8_bit import escape_area
from pcb.harness import CopperLayer, CopperPath, Net, Point, RouteStage, Via
from shared import dimensions
from shared.electronics.hall_sensor import HallSensorPin
from shared.electronics.tca9554 import Tca9554Pin

if TYPE_CHECKING:
    from pcb.board.board import Board
    from pcb.components.gpio_expanders.gpio_expander_8_bit import GpioExpander8Bit
    from pcb.components.hall_sensors.hall_sensor import HallSensor
    from pcb.harness import Endpoint
    from pcb.harness.base.pcbnew.design_rules import RuleArea

TOP, BOTTOM = CopperLayer.TOP, CopperLayer.BOTTOM
OUTPUT = HallSensorPin.ACTIVE_LOW_OUTPUT


@dataclass(frozen=True)
class Way:
    """Where a line of a bank runs, measured from the middle of its expander."""

    column_mm: float
    # Without a lane of its own, the line runs level with the output pad of its sensor.
    lane_mm: float | None = None


# A line to a far sensor passes the near one on the side of the LEDs. The two columns to
# the lower sensors pass between the two vias of an LED's capacitor.
UPPER_NEAR, UPPER_FAR = Way(12.0), Way(9.0, 24.0)
LOWER_NEAR, LOWER_FAR = Way(6.3), Way(7.6, -17.5)
# A sensor further than this from its expander, along the row, is a far one.
FAR_SENSOR_MM = dimensions.SQUARE_SIZE_MM
# The output pad is on the left of the sensor. This far from the middle of the sensor, a
# line is clear of the two supply vias on that side.
SENSOR_APPROACH_MM = 3.7
# Beside an expander its rule area allows a finer track, up to 8 mm from the middle.
FINE_REACH_MM = 7.7

# The bus, either side of the middle of every expander, between its two rows of pins.
SDA_OFFSET_MM, SCL_OFFSET_MM = 0.6, -0.6
# From the strip's right end to the columns of expanders, behind the strip.
SDA_REAR_LANE_Y_MM, SCL_REAR_LANE_Y_MM = -152.0, -153.5
# In the first column the clock crosses the data lane on top, and dives again here.
SCL_BRIDGE_END_Y_MM = -150.5


def sense_copper(board: Board) -> RouteStage:
    """One line from each sensor to its own input of the bank's expander."""
    return joined(
        _sense_line(sensor, *board.sense_input(square))
        for square, sensor in board.sensors.items()
    )


def _sense_line(
    sensor: HallSensor, expander: GpioExpander8Bit, pin: Tca9554Pin
) -> RouteStage:
    middle, start = expander.placement, expander.pin_position(pin)
    pad = sensor.pin_position(OUTPUT)
    approach = Point(sensor.placement.x_mm - SENSOR_APPROACH_MM, pad.y_mm)
    is_upper = pad.y_mm > middle.y_mm
    near, far = (UPPER_NEAR, UPPER_FAR) if is_upper else (LOWER_NEAR, LOWER_FAR)
    is_far = abs(sensor.placement.x_mm - middle.x_mm) > FAR_SENSOR_MM
    way = far if is_far else near

    column = middle.x_mm + _outward(expander, pin) * way.column_mm
    lane = pad.y_mm if way.lane_mm is None else middle.y_mm + way.lane_mm
    corners = (
        Point(column, start.y_mm),
        Point(column, lane),
        *(() if way.lane_mm is None else (Point(approach.x_mm, lane), approach)),
    )
    if is_upper:
        return _on_top(sensor, expander, pin, corners)
    return _underneath(sensor, expander, pin, corners, approach)


def _on_top(
    sensor: HallSensor,
    expander: GpioExpander8Bit,
    pin: Tca9554Pin,
    corners: tuple[Point, ...],
) -> RouteStage:
    net, reach = sensor.net(OUTPUT), _outward(expander, pin) * FINE_REACH_MM
    leave = Point(expander.placement.x_mm + reach, corners[0].y_mm)
    return RouteStage(
        (
            _fine_track(expander, net, expander.endpoint(pin), leave),
            CopperPath(net, (leave, *corners, sensor.endpoint(OUTPUT))),
        )
    )


def _underneath(
    sensor: HallSensor,
    expander: GpioExpander8Bit,
    pin: Tca9554Pin,
    corners: tuple[Point, ...],
    rise: Point,
) -> RouteStage:
    """Dive where the package has the via of this pin, and rise beside the sensor."""
    net, start = sensor.net(OUTPUT), expander.pin_position(pin)
    stub = expander.definition.routing.signal_distance(str(pin))
    dive = Point(start.x_mm + _outward(expander, pin) * stub, start.y_mm)
    under = corners if corners[-1] == rise else (*corners, rise)
    return RouteStage(
        paths=(
            _fine_track(expander, net, expander.endpoint(pin), dive),
            _fine_track(expander, net, dive, corners[0], BOTTOM),
            _under(net, *under),
            CopperPath(net, (rise, sensor.endpoint(OUTPUT))),
        ),
        vias=(_fine_via(expander, net, dive), standard_via(net, rise)),
    )


def _outward(expander: GpioExpander8Bit, pin: Tca9554Pin) -> int:
    """The direction from the middle of the package to this row of its pins."""
    return 1 if expander.pin_position(pin).x_mm > expander.placement.x_mm else -1


def bus_copper(board: Board) -> RouteStage:
    """Continue the strip's two lines to every expander."""
    expanders = tuple(board.sensor_banks.values())
    return joined(
        (
            _data_trunks(expanders),
            _clock_trunks(expanders),
            *(_bus_taps(expander) for expander in expanders),
        )
    )


def _data_trunks(expanders: tuple[GpioExpander8Bit, ...]) -> RouteStage:
    """Up to the lane behind the strip, along it, and up below both columns."""
    west, east, end_y = _columns(expanders, SDA_OFFSET_MM, Tca9554Pin.I2C_DATA)
    start = board_point(SDA_COLUMN_X_MM, PLAYING_AREA_FRONT_Y_MM)
    lane = board_point(SDA_COLUMN_X_MM, SDA_REAR_LANE_Y_MM)
    net, lane_y = BoardNet.I2C_SDA, lane.y_mm
    return RouteStage(
        (
            _trunk(net, start, lane, Point(west, lane_y), Point(west, end_y)),
            _trunk(net, Point(east, lane_y), Point(east, end_y)),
        )
    )


def _clock_trunks(expanders: tuple[GpioExpander8Bit, ...]) -> RouteStage:
    """The same in front of the data lane, which the first column has to cross."""
    west, east, end_y = _columns(expanders, SCL_OFFSET_MM, Tca9554Pin.I2C_CLOCK)
    start = board_point(SCL_COLUMN_X_MM, PLAYING_AREA_FRONT_Y_MM)
    lane = board_point(SCL_COLUMN_X_MM, SCL_REAR_LANE_Y_MM)
    net, lane_y = BoardNet.I2C_SCL, lane.y_mm
    rise = Point(east, lane_y)
    dive = Point(east, board_point(0, SCL_BRIDGE_END_Y_MM).y_mm)
    return RouteStage(
        paths=(
            _trunk(net, start, lane, Point(west, lane_y), Point(west, end_y)),
            _trunk(net, rise, dive, layer=TOP),
            _trunk(net, dive, Point(east, end_y)),
        ),
        vias=(standard_via(net, rise), standard_via(net, dive)),
    )


def _columns(
    expanders: tuple[GpioExpander8Bit, ...], offset_mm: float, pin: Tca9554Pin
) -> tuple[float, float, float]:
    """Where a line runs below the two columns of expanders, and where it ends."""
    middles = {expander.placement.x_mm for expander in expanders}
    end_y = max(expander.pin_position(pin).y_mm for expander in expanders)
    return min(middles) + offset_mm, max(middles) + offset_mm, end_y


def _bus_taps(expander: GpioExpander8Bit) -> RouteStage:
    """From the lines below the package to its two pins."""
    taps: list[RouteStage] = []
    for pin, offset in (
        (Tca9554Pin.I2C_DATA, SDA_OFFSET_MM),
        (Tca9554Pin.I2C_CLOCK, SCL_OFFSET_MM),
    ):
        net = expander.net(pin)
        rise = Point(expander.placement.x_mm + offset, expander.pin_position(pin).y_mm)
        tap = _fine_track(expander, net, rise, expander.endpoint(pin))
        taps.append(RouteStage((tap,), (_fine_via(expander, net, rise),)))
    return joined(taps)


def _trunk(net: Net, *points: Point, layer: CopperLayer = BOTTOM) -> CopperPath:
    return CopperPath(net, points, layer, BUS_TRACK_MM)


def _under(net: Net, *points: Point) -> CopperPath:
    return CopperPath(net, points, layer=BOTTOM)


def _fine_track(
    expander: GpioExpander8Bit,
    net: Net,
    start: Endpoint | Point,
    end: Endpoint | Point,
    layer: CopperLayer = TOP,
) -> CopperPath:
    return CopperPath(net, (start, end), layer, _fine_copper(expander).track_width_mm)


def _fine_via(expander: GpioExpander8Bit, net: Net, center: Point) -> Via[Net]:
    fine = _fine_copper(expander)
    return Via(net, center, fine.via_diameter_mm, fine.via_drill_mm)


def _fine_copper(expander: GpioExpander8Bit) -> RuleArea:
    """The finer sizes that the package allows around itself."""
    return escape_area(expander.reference, expander.placement)
