"""Copper of the parts beside the header of the ribbon: supply, pull resistors, touch bus.

`strip.py` brings each line up on top and through its series resistor. Behind the row of these
resistors stand the pull-ups. Between the pins of the header and the opening stand a capacitor
of the backlight line, the two MOSFETs of the touch bus and the protection array.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.wiring.copper import (
    BOTTOM,
    TOP,
    Position,
    StripPads,
    joined,
    track,
    via,
)
from pcb.board.wiring.strip import cable_resistor_ends
from pcb.harness import RouteStage
from shared import dimensions
from shared.components.touchscreen import TOUCHSCREEN_PIN_PITCH_MM
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.touch_bus_mosfet import TouchBusMosfetPin
from shared.wiring import HostSignal, behind_cable_resistor

if TYPE_CHECKING:
    from pcb.board.board import Board

# The ground pads of these parts get their copper here instead of an automatic via.
HAND_WIRED_PARTS = (Ref.DISPLAY_SUPPLY, Ref.TOUCH_ESD)

# Wide enough for the current that trips the fuse, until it does.
SUPPLY_TRACK_MM = 0.6
# Beside and below the MOSFETs, on the way to the four corners of the array.
DATA_COLUMN_X_MM = 51.85
CLOCK_COLUMN_X_MM = 54.2
CLOCK_DIVE_X_MM = 54.9
RESET_COLUMN_X_MM = 54.85
INTERRUPT_COLUMN_X_MM = 55.4
ARRAY_VIAS_Y_MM = -218.9


def display_copper(board: Board) -> RouteStage:
    pads = StripPads(board)
    return joined((_supply(pads), _resting_levels(pads), _touch_bus(pads)))


def _supply(pads: StripPads) -> RouteStage:
    """From the fuse past the large capacitor to pin 1, and on to the small one.

    The large one stands above the lanes of the screen, where no via can go down to a plane.
    Its ground is the pin beside that of its supply, which goes through every plane.
    """
    net = BoardNet.SCREEN_5V
    fuse, pin = pads.on(Ref.DISPLAY_FUSE, net), pads.on(Ref.DISPLAY_CONNECTOR, net)
    large, small = pads.on(Ref.DISPLAY_SUPPLY, net), pads.on(Ref.DISPLAY_BYPASS, net)
    back = pads.on(Ref.DISPLAY_SUPPLY, BoardNet.GROUND)
    ground_pin = pads.on(Ref.DISPLAY_CONNECTOR, BoardNet.GROUND)
    return RouteStage(
        (
            track(net, TOP, fuse, (large.x, fuse.y), large, width_mm=SUPPLY_TRACK_MM),
            track(net, TOP, large, (large.x, pin.y), pin, width_mm=SUPPLY_TRACK_MM),
            track(net, TOP, pin, (small.x, pin.y), small),
            track(
                BoardNet.GROUND,
                TOP,
                back,
                (back.x, ground_pin.y),
                ground_pin,
                width_mm=SUPPLY_TRACK_MM,
            ),
        )
    )


def _resting_levels(pads: StripPads) -> RouteStage:
    """Straight on in the row: from the series resistor to the one behind it, and from the pin
    of the backlight to its capacitor."""
    backlight = BoardNet.LCD_BL_PWM_CABLE
    return RouteStage(
        (
            track(
                backlight,
                TOP,
                pads.on(Ref.DISPLAY_CONNECTOR, backlight),
                pads.on(Ref.BACKLIGHT_FILTER, backlight),
            ),
            *(
                track(net, TOP, pads.on(series, net), pads.on(behind, net))
                for net, series, behind in (
                    (
                        BoardNet.LCD_RST_N,
                        Ref.DISPLAY_RESET_SERIES,
                        Ref.DISPLAY_RESET_PULL_UP,
                    ),
                    (
                        BoardNet.LCD_BL_PWM,
                        Ref.BACKLIGHT_SERIES,
                        Ref.BACKLIGHT_PULL_DOWN,
                    ),
                    (BoardNet.TOUCH_SCL, Ref.TOUCH_SCL_SERIES, Ref.TOUCH_SCL_PULL_UP),
                    (BoardNet.TOUCH_SDA, Ref.TOUCH_SDA_SERIES, Ref.TOUCH_SDA_PULL_UP),
                    (
                        BoardNet.TOUCH_RST_N,
                        Ref.TOUCH_RESET_SERIES,
                        Ref.TOUCH_RESET_PULL_UP,
                    ),
                )
            ),
        )
    )


def _touch_bus(pads: StripPads) -> RouteStage:
    data, clock = BoardNet.TOUCH_SDA_5V, BoardNet.TOUCH_SCL_5V
    reset, interrupt = BoardNet.TOUCH_RST_N_CABLE, BoardNet.TOUCH_INT_N_CABLE
    data_pin, clock_pin, reset_pin, interrupt_pin = (
        pads.on(Ref.DISPLAY_CONNECTOR, net) for net in (data, clock, reset, interrupt)
    )
    at_data, at_clock, at_reset, at_interrupt = (
        pads.on(Ref.TOUCH_ESD, net) for net in (data, clock, reset, interrupt)
    )
    drains = {
        net: pads.on(shifter, net)
        for net, shifter in (
            (data, Ref.TOUCH_SDA_SHIFTER),
            (clock, Ref.TOUCH_SCL_SHIFTER),
        )
    }
    # Below the array, because beside it the opening is too near.
    array_ground = pads.on(Ref.TOUCH_ESD, BoardNet.GROUND)
    ground_dive: Position = (
        dimensions.STRIP_PLACEMENTS[Ref.TOUCH_ESD].x_mm,
        array_ground.y,
    )
    clock_dive: Position = (CLOCK_DIVE_X_MM, clock_pin.y)
    clock_rise: Position = (at_clock.x, ARRAY_VIAS_Y_MM)
    reset_rise: Position = (RESET_COLUMN_X_MM, ARRAY_VIAS_Y_MM)
    return joined(
        (
            _to_shifter(pads, HostSignal.TOUCH_SDA, Ref.TOUCH_SDA_SHIFTER),
            _to_shifter(pads, HostSignal.TOUCH_SCL, Ref.TOUCH_SCL_SHIFTER),
            RouteStage(
                paths=(
                    track(BoardNet.GROUND, TOP, array_ground, ground_dive),
                    track(
                        data,
                        TOP,
                        data_pin,
                        drains[data],
                        (DATA_COLUMN_X_MM, data_pin.y),
                        (DATA_COLUMN_X_MM, at_data.y),
                        at_data,
                    ),
                    track(clock, TOP, clock_pin, clock_dive, drains[clock]),
                    track(
                        clock,
                        BOTTOM,
                        clock_dive,
                        (CLOCK_COLUMN_X_MM, clock_pin.y),
                        (CLOCK_COLUMN_X_MM, ARRAY_VIAS_Y_MM),
                        clock_rise,
                    ),
                    track(clock, TOP, clock_rise, at_clock),
                    track(
                        reset,
                        BOTTOM,
                        reset_pin,
                        (RESET_COLUMN_X_MM, reset_pin.y),
                        reset_rise,
                    ),
                    track(reset, TOP, reset_rise, at_reset),
                    track(
                        interrupt,
                        TOP,
                        interrupt_pin,
                        (INTERRUPT_COLUMN_X_MM, interrupt_pin.y),
                        (INTERRUPT_COLUMN_X_MM, at_interrupt.y),
                        at_interrupt,
                    ),
                ),
                vias=(
                    via(BoardNet.GROUND, ground_dive),
                    via(clock, clock_dive),
                    via(clock, clock_rise),
                    via(reset, reset_rise),
                ),
            ),
        )
    )


def _to_shifter(pads: StripPads, signal: HostSignal, shifter: Ref) -> RouteStage:
    """From the resistor of the line, between its pin and the next one, to the MOSFET."""
    _, (resistor_x, row_y) = cable_resistor_ends(signal)
    source = pads.pin(shifter, TouchBusMosfetPin.SOURCE)
    half_pitch = TOUCHSCREEN_PIN_PITCH_MM / 2
    between_y = row_y - half_pitch
    return RouteStage(
        (
            track(
                BoardNet(behind_cable_resistor(signal)),
                TOP,
                (resistor_x, row_y),
                (resistor_x - half_pitch, between_y),
                (source.x, between_y),
                source,
            ),
        )
    )
