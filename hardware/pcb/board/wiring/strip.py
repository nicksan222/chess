"""Planned copper of the strip: 23 nets between the Pi and the rest of the strip.

Seen from above, with the board's front edge at the bottom:

    LED switch <--- rear --+                             +----- rear -----+
    and buffer             |  +---------------+          |  +----------+  |
                           |  |    screen     |   cable  |  |    Pi    |  |
                           |  |    opening    |  contact +  |  sockets |  +-- front --+
                           |  +---------------+             +----------+              |
                           +------------------------ front ------------------------ header

- Screen and touch, eleven lines: west in front of the antenna areas, back between the
  header and the Pi opening, west behind that opening, then forward to the cable contact.
- LED data, clock, enable and fault: west along the front edge, back beside the screen.
- Sensor bus and console: straight back, between the header pins and the antenna areas.

Positions are those of the shared contract, or lanes beside something in it. They are in
its coordinates, from the centre of the playing area; `_track` and `_via` convert them.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from itertools import pairwise
from math import dist
from types import MappingProxyType

from pcb.board.nets import BoardNet
from pcb.board.placement import board_point
from pcb.harness import CopperLayer, CopperPath, Net, RouteStage, Via
from shared import dimensions
from shared.components.display_connector import (
    DISPLAY_CONTACT_COUNT,
    DISPLAY_CONTACT_PITCH_MM,
)
from shared.dimensions.raspberry_pi import PI_HEADER_CENTER_MM, PI_HEADER_PITCH_MM
from shared.electronics.base import ComponentReference
from shared.electronics.display_connector import DisplayConnectorPin
from shared.wiring import (
    HEADER_NETS,
    SERIES_TERMINATED_SIGNALS,
    HostSignal,
    behind_series_resistor,
)

# Board millimetres from the centre of the playing area, as in the shared contract.
type Position = tuple[float, float]

TOP, BOTTOM = CopperLayer.TOP, CopperLayer.BOTTOM


@dataclass(frozen=True)
class CopperSize:
    """Track width and via of one part of the plan."""

    track_mm: float
    via_mm: float
    drill_mm: float


# Data sheet section 4. It gives no drill for the finer via: 0.2 mm is the smallest that
# the harness accepts, and leaves the widest copper ring.
STRIP_COPPER = CopperSize(track_mm=0.20, via_mm=0.6, drill_mm=0.3)
CONTACT_COPPER = CopperSize(track_mm=0.15, via_mm=0.5, drill_mm=0.2)


@dataclass(frozen=True)
class Lanes:
    """Parallel lanes of one bundle: where the first one runs, and the step to the next."""

    first_mm: float
    step_mm: float

    def at(self, lane: int) -> float:
        return self.first_mm + lane * self.step_mm


# --- Landmarks of the shared contract ----------------------------------------
SCREEN = dimensions.PCB_SCREEN_OPENING_MM
PI_SOCKETS = dimensions.PCB_PI_OPENING_MM
FULL_SIZE_ANTENNA, ZERO_ANTENNA = dimensions.ANTENNA_KEEPOUTS_MM
PI_SPACER_COLUMN_X_MM = min(x for x, _ in dimensions.PI_SPACER_POSITIONS_MM)
PLAYING_AREA_FRONT_Y_MM = -dimensions.PLAYING_SPAN_MM / 2
HEADER_CENTER_Y_MM = PI_HEADER_CENTER_MM[1]

# Half the distance between the two track ends at an 0603 resistor, inside its pads.
RESISTOR_REACH_MM = 0.75
# From the middle of the cable connector to its row of pads, on the side of the Pi.
CONTACT_REACH_MM = 2.0

# --- Screen and touch --------------------------------------------------------
# One lane each, in the order in which the lines leave the header, from the west. Lane 0
# is the inner one on the whole way round the Pi opening, so no two lines ever cross.
SCREEN_LINES = (
    (HostSignal.LCD_BL_PWM, DisplayConnectorPin.BACKLIGHT),
    (HostSignal.LCD_SCLK, DisplayConnectorPin.CLOCK),
    (HostSignal.LCD_CS_N, DisplayConnectorPin.DISPLAY_SELECT_N),
    (HostSignal.LCD_MISO, DisplayConnectorPin.DATA_FROM_DISPLAY),
    (HostSignal.LCD_DC, DisplayConnectorPin.DATA_OR_COMMAND),
    (HostSignal.LCD_MOSI, DisplayConnectorPin.DATA_TO_DISPLAY),
    (HostSignal.TOUCH_SCL, DisplayConnectorPin.TOUCH_CLOCK),
    (HostSignal.TOUCH_SDA, DisplayConnectorPin.TOUCH_DATA),
    (HostSignal.LCD_RST_N, DisplayConnectorPin.DISPLAY_RESET_N),
    (HostSignal.TOUCH_RST_N, DisplayConnectorPin.TOUCH_RESET_N),
    (HostSignal.TOUCH_INT_N, DisplayConnectorPin.TOUCH_INTERRUPT_N),
)
# A 0.6 mm via beside a track of the next lane leaves 0.2 mm.
BUNDLE_STEP_MM = 0.6
# The last lane keeps 1.5 mm from the antenna area of the Zero 2 W.
FRONT_LANES_Y = Lanes(
    ZERO_ANTENNA.y0 - 1.5 - (len(SCREEN_LINES) - 1) * BUNDLE_STEP_MM, BUNDLE_STEP_MM
)
# Beside the brass spacers of the Pi, which touch the underside.
EAST_COLUMNS_X = Lanes(PI_SPACER_COLUMN_X_MM + 4.0, BUNDLE_STEP_MM)
REAR_LANES_Y = Lanes(PI_SOCKETS.y1 + 1.2, BUNDLE_STEP_MM)
WEST_COLUMNS_X = Lanes(PI_SOCKETS.x0 - 1.4, -BUNDLE_STEP_MM)

# --- LED lines ---------------------------------------------------------------


@dataclass(frozen=True)
class LedLane:
    """The way of one LED line round the front of the screen opening."""

    front_y_mm: float
    # Column between the screen opening and the board screw west of it.
    west_of_screen_mm: float
    rear_y_mm: float
    # Where the plan ends, just before the first part of the LED supply.
    end_x_mm: float

    @property
    def column_x_mm(self) -> float:
        return SCREEN.x0 - self.west_of_screen_mm


LED_LANES = MappingProxyType(
    {
        HostSignal.LED_CLK: LedLane(-237.1, 4.0, -166.0, -122.0),
        HostSignal.LED_DATA: LedLane(-238.0, 5.0, -165.0, -122.0),
        HostSignal.LED_EN: LedLane(-236.0, 6.0, -167.0, -112.0),
        HostSignal.LED_FAULT_N: LedLane(-237.2, 7.0, -168.0, -111.0),
    }
)

# --- Sensor bus and console --------------------------------------------------
# West of the antenna area of the full-size models.
SDA_COLUMN_X_MM = FULL_SIZE_ANTENNA.x0 - 0.8
SCL_COLUMN_X_MM = FULL_SIZE_ANTENNA.x0 - 1.55
# Where the two bus lines step sideways from their pins to these columns.
SDA_STEP_Y_MM = -229.35
SCL_STEP_Y_MM = -229.4
# East of the antenna area of the Zero 2 W, and in front of it.
RX_COLUMN_X_MM = ZERO_ANTENNA.x1 + 0.9
RX_STEP_Y_MM = ZERO_ANTENNA.y0 - 0.5
# Behind every screen lane.
TX_LANE_Y_MM = -164.4
RX_LANE_Y_MM = -165.0


def strip_copper() -> RouteStage:
    """Every planned track and via of the strip."""
    return _joined(
        (
            *(
                _screen_line(lane, signal, contact)
                for lane, (signal, contact) in enumerate(SCREEN_LINES)
            ),
            _buffered_led_line(HostSignal.LED_CLK),
            _buffered_led_line(HostSignal.LED_DATA),
            _led_control_line(HostSignal.LED_EN),
            _led_control_line(HostSignal.LED_FAULT_N),
            _sensor_bus(),
            _console(),
        )
    )


def _joined(stages: Iterable[RouteStage]) -> RouteStage:
    parts = tuple(stages)
    return RouteStage(
        paths=tuple(path for part in parts for path in part.paths),
        vias=tuple(via for part in parts for via in part.vias),
    )


# --- Lines -------------------------------------------------------------------


def _screen_line(
    lane: int, signal: HostSignal, contact: DisplayConnectorPin
) -> RouteStage:
    """Round the Pi opening in one lane, then down the column to the cable contact."""
    front, rear = FRONT_LANES_Y.at(lane), REAR_LANES_Y.at(lane)
    east, west = EAST_COLUMNS_X.at(lane), WEST_COLUMNS_X.at(lane)
    pad = _contact(contact)
    landing = (west, pad[1])
    net = _net_after_resistor(signal)
    way_out, start = _to_front_lane(signal, front)
    return _joined(
        (
            way_out,
            RouteStage(
                paths=(
                    _track(net, TOP, start, (east, front)),
                    _track(net, BOTTOM, (east, front), (east, rear)),
                    _track(net, TOP, (east, rear), (west, rear), landing),
                    _track(net, BOTTOM, landing, pad, size=CONTACT_COPPER),
                ),
                vias=(
                    _via(net, (east, front)),
                    _via(net, (east, rear)),
                    _via(net, landing, size=CONTACT_COPPER),
                ),
            ),
        )
    )


def _to_front_lane(signal: HostSignal, front_y: float) -> tuple[RouteStage, Position]:
    """From the header pin to the line's front lane, and where it joins that lane.

    A clock or data output passes its resistor, which stands on top behind the pin. The
    others leave on the underside, below the front lanes of their neighbours.
    """
    if signal in SERIES_TERMINATED_SIGNALS:
        at_pi, far_end = _resistor_ends(signal)
        start = (far_end[0], front_y)
        paths = (
            _track(BoardNet(signal), TOP, _pin(signal), at_pi),
            _track(_net_after_resistor(signal), TOP, far_end, start),
        )
        return RouteStage(paths), start
    net = BoardNet(signal)
    escape = _leave_header(signal, front_y)
    start = (escape[-1][0], front_y)
    return RouteStage(
        (_track(net, BOTTOM, *escape, start),), (_via(net, start),)
    ), start


def _buffered_led_line(signal: HostSignal) -> RouteStage:
    """Data or clock, through its resistor, to the LED buffer.

    It stays on top along the edge, where the underside belongs to the two control lines,
    and dives below the parts of the LED supply.
    """
    lane = LED_LANES[signal]
    net = _net_after_resistor(signal)
    at_pi, far_end = _resistor_ends(signal)
    corner = (lane.column_x_mm, lane.rear_y_mm)
    return RouteStage(
        paths=(
            _track(BoardNet(signal), TOP, _pin(signal), at_pi),
            _track(
                net,
                TOP,
                far_end,
                (far_end[0], lane.front_y_mm),
                (lane.column_x_mm, lane.front_y_mm),
                corner,
            ),
            _track(net, BOTTOM, corner, (lane.end_x_mm, lane.rear_y_mm)),
        ),
        vias=(_via(net, corner),),
    )


def _led_control_line(signal: HostSignal) -> RouteStage:
    """Enable or fault, on the underside all the way to the LED switch."""
    lane = LED_LANES[signal]
    escape = _leave_header(signal, lane.front_y_mm)
    return RouteStage(
        (
            _track(
                BoardNet(signal),
                BOTTOM,
                *escape,
                (escape[-1][0], lane.front_y_mm),
                (lane.column_x_mm, lane.front_y_mm),
                (lane.column_x_mm, lane.rear_y_mm),
                (lane.end_x_mm, lane.rear_y_mm),
            ),
        )
    )


def _sensor_bus() -> RouteStage:
    """Both lines straight back to the first row of squares, where the router takes over."""
    sda, scl = _pin(HostSignal.I2C_SDA), _pin(HostSignal.I2C_SCL)
    return RouteStage(
        (
            _track(
                BoardNet.I2C_SDA,
                BOTTOM,
                sda,
                (sda[0], SDA_STEP_Y_MM),
                (SDA_COLUMN_X_MM, SDA_STEP_Y_MM),
                (SDA_COLUMN_X_MM, PLAYING_AREA_FRONT_Y_MM),
            ),
            _track(
                BoardNet.I2C_SCL,
                BOTTOM,
                scl,
                (SCL_COLUMN_X_MM, SCL_STEP_Y_MM),
                (SCL_COLUMN_X_MM, PLAYING_AREA_FRONT_Y_MM),
            ),
        )
    )


def _console() -> RouteStage:
    """Transmit and receive, behind the screen lanes to their two pads."""
    middle_x, pads_y = dimensions.STRIP_PLACEMENTS[
        ComponentReference.UART_PADS
    ].centre_mm
    receive_x = middle_x + dimensions.UART_PAD_PITCH_MM
    tx = _leave_header(HostSignal.UART_TX, TX_LANE_Y_MM)
    rx = _leave_header(HostSignal.UART_RX, RX_STEP_Y_MM)
    return RouteStage(
        (
            _track(
                BoardNet.UART_TX,
                BOTTOM,
                *tx,
                (tx[-1][0], TX_LANE_Y_MM),
                (middle_x, TX_LANE_Y_MM),
                (middle_x, pads_y),
            ),
            _track(
                BoardNet.UART_RX,
                BOTTOM,
                *rx,
                (rx[-1][0], RX_STEP_Y_MM),
                (RX_COLUMN_X_MM, RX_STEP_Y_MM),
                (RX_COLUMN_X_MM, RX_LANE_Y_MM),
                (receive_x, RX_LANE_Y_MM),
                (receive_x, pads_y),
            ),
        )
    )


# --- Places ------------------------------------------------------------------


def _pin(signal: HostSignal) -> Position:
    """The header pin that carries a signal."""
    number = next(int(pin.value) for pin, net in HEADER_NETS.items() if net == signal)
    return dimensions.pi_header_pin_xy(number)


def _leave_header(signal: HostSignal, target_y: float) -> tuple[Position, ...]:
    """The pin, then the gap between two pins of the other row if that is in the way."""
    x, y = _pin(signal)
    if (y > HEADER_CENTER_Y_MM) == (target_y > HEADER_CENTER_Y_MM):
        return ((x, y),)
    return ((x, y), (x + PI_HEADER_PITCH_MM / 2, HEADER_CENTER_Y_MM))


_SERIES_RESISTORS = MappingProxyType(
    {
        HostSignal.LCD_SCLK: ComponentReference.DISPLAY_CLOCK_SERIES,
        HostSignal.LCD_MOSI: ComponentReference.DISPLAY_DATA_SERIES,
        HostSignal.LED_CLK: ComponentReference.LED_CLOCK_HOST_SERIES,
        HostSignal.LED_DATA: ComponentReference.LED_DATA_HOST_SERIES,
    }
)


def _resistor_ends(signal: HostSignal) -> tuple[Position, Position]:
    """The two ends of a signal's upright series resistor, the Pi's end first."""
    x, y = dimensions.STRIP_PLACEMENTS[_SERIES_RESISTORS[signal]].centre_mm
    behind_the_header = y > HEADER_CENTER_Y_MM
    away = RESISTOR_REACH_MM if behind_the_header else -RESISTOR_REACH_MM
    return (x, y - away), (x, y + away)


def _contact(pin: DisplayConnectorPin) -> Position:
    """The pad of a cable contact. Contact 1 is the one nearest to the front edge."""
    x, y = dimensions.STRIP_PLACEMENTS[ComponentReference.DISPLAY_CONNECTOR].centre_mm
    from_middle = int(pin.value) - (DISPLAY_CONTACT_COUNT + 1) / 2
    return (x + CONTACT_REACH_MM, y + from_middle * DISPLAY_CONTACT_PITCH_MM)


def _net_after_resistor(signal: HostSignal) -> BoardNet:
    """The net that leaves the area of the Pi: behind the resistor, if there is one."""
    if signal in SERIES_TERMINATED_SIGNALS:
        return BoardNet(behind_series_resistor(signal))
    return BoardNet(signal)


# --- Copper ------------------------------------------------------------------


def _track(
    net: BoardNet,
    layer: CopperLayer,
    *corners: Position,
    size: CopperSize = STRIP_COPPER,
) -> CopperPath:
    # A corner on top of the one before it adds no track.
    kept = (end for start, end in pairwise(corners) if dist(start, end) > 0.001)
    points = tuple(board_point(*corner) for corner in (corners[0], *kept))
    return CopperPath(net, points, layer, size.track_mm)


def _via(net: BoardNet, at: Position, size: CopperSize = STRIP_COPPER) -> Via[Net]:
    return Via(net, board_point(*at), size.via_mm, size.drill_mm)
