"""Copper of the parts beside the display connector: pull resistors and touch protection.

The lines of the screen come down on top, one column each, between the Pi opening and the
connector. The parts stand on the other side of the columns, so a branch leaves its column
on the underside and rises in front of its part. Only the innermost line has a free way.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.wiring.copper import (
    BOTTOM,
    TOP,
    Position,
    StripPad,
    StripPads,
    joined,
    track,
    via,
)
from pcb.board.wiring.strip import SCREEN_LINES, WEST_COLUMNS_X
from pcb.harness import RouteStage
from shared.electronics.references import ComponentReference as Ref

if TYPE_CHECKING:
    from pcb.board.board import Board

# Where the branches to the row of resistors rise.
RESISTOR_VIA_X_MM = 55.4
# The reset line passes behind the protection array to its far side.
RESET_LANE_Y_MM = -180.1
# The data line passes between the pads of the resistor behind its own.
TOUCH_DATA_COLUMN_X_MM = 53.0


def display_copper(board: Board) -> RouteStage:
    pads = StripPads(board)
    return joined((_backlight(pads), _touch(pads)))


def _backlight(pads: StripPads) -> RouteStage:
    net = BoardNet.LCD_BL_PWM
    return _branch(net, pads.on(Ref.BACKLIGHT_PULL_DOWN, net))


def _touch(pads: StripPads) -> RouteStage:
    """Each line of the touch panel, past its pull-up to the protection array."""
    clock, data = BoardNet.TOUCH_SCL, BoardNet.TOUCH_SDA
    reset, interrupt = BoardNet.TOUCH_RST_N, BoardNet.TOUCH_INT_N
    clock_pull_up = pads.on(Ref.TOUCH_SCL_PULL_UP, clock)
    data_pull_up = pads.on(Ref.TOUCH_SDA_PULL_UP, data)
    clock_pin, data_pin, reset_pin, interrupt_pin = (
        pads.on(Ref.TOUCH_ESD, net) for net in (clock, data, reset, interrupt)
    )
    between = TOUCH_DATA_COLUMN_X_MM
    aside = data_pull_up.x - between
    turn = data_pin.y - (between - data_pin.x)
    reset_rise = (reset_pin.x, RESET_LANE_Y_MM)
    reset_dive = (_column_x(reset), RESET_LANE_Y_MM)
    return joined(
        (
            _branch(clock, clock_pull_up),
            _branch(data, data_pull_up),
            RouteStage(
                paths=(
                    track(
                        clock,
                        TOP,
                        (RESISTOR_VIA_X_MM, clock_pull_up.y),
                        (RESISTOR_VIA_X_MM, clock_pin.y),
                        clock_pin,
                    ),
                    track(
                        data,
                        TOP,
                        data_pull_up,
                        (between, data_pull_up.y + aside),
                        (between, turn),
                        data_pin,
                    ),
                    track(reset, BOTTOM, reset_dive, reset_rise),
                    track(reset, TOP, reset_rise, reset_pin),
                    track(
                        interrupt,
                        TOP,
                        (_column_x(interrupt), interrupt_pin.y),
                        interrupt_pin,
                    ),
                ),
                vias=(via(reset, reset_dive), via(reset, reset_rise)),
            ),
        )
    )


def _branch(net: BoardNet, pad: StripPad) -> RouteStage:
    """From the column of a line, below its neighbours, to a resistor."""
    dive: Position = (_column_x(net), pad.y)
    rise: Position = (RESISTOR_VIA_X_MM, pad.y)
    return RouteStage(
        paths=(track(net, BOTTOM, dive, rise), track(net, TOP, rise, pad)),
        vias=(via(net, dive), via(net, rise)),
    )


def _column_x(net: BoardNet) -> float:
    """Where a line of the screen comes down from behind the Pi opening."""
    (lane,) = (
        lane
        for lane, (signal, _) in enumerate(SCREEN_LINES)
        if signal.value == net.label
    )
    return WEST_COLUMNS_X.at(lane)
