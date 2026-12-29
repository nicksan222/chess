"""Copper between the strip and the first LED: supply switch, buffer and pull resistors.

Seen from above:

      to the first LED       LED_5V plane, reached through the vias of the top pour
         |  |                                 |
    data |  | clock  (1 k)   LED_5V to the buffer   +------ pour ------+
    (56 ohms, 10 k) buffer ---------------------    |  switch    bulk  |

The four lines from the Pi arrive on the underside, where `strip.py` ends them. Data and
clock stay on top from the buffer to the end of the LED chain.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pcb.board.nets import BoardNet
from pcb.board.planes import LED_5V_ON_TOP
from pcb.board.wiring.copper import (
    BOTTOM,
    POWER_COPPER,
    TOP,
    StripPads,
    by_column,
    joined,
    pad_of,
    track,
    via,
)
from pcb.board.wiring.strip import LED_LANES
from pcb.harness import RouteStage
from shared.electronics.ahct125 import Ahct125Pin
from shared.electronics.led_current_switch import LedCurrentSwitchPin
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import Sk9822Pin
from shared.wiring import HostSignal

if TYPE_CHECKING:
    from pcb.board.board import Board

GROUND, LED_5V = BoardNet.GROUND, BoardNet.LED_5V
# The supply pads of these parts get their copper here. Below them, the automatic via of an
# LED_5V pad would meet the +5V plane.
HAND_WIRED_PARTS = (
    Ref.LED_SWITCH_INPUT,
    Ref.LED_SWITCH_OUTPUT,
    Ref.LED_LEVEL_SHIFTER,
    Ref.LED_LEVEL_SHIFTER_BYPASS,
)
# The buffer's ground vias stand this far behind the middle of their pads.
BUFFER_VIA_MM = 1.35
CAPACITOR_VIA_MM = 1.25

# --- Switch ------------------------------------------------------------------
SUPPLY_COPPER_MM, BULK_COPPER_MM = 0.8, 1.5
# +5V comes up from its plane in front of the lanes of the LED lines.
SWITCH_INPUT_VIA_Y_MM = -169.4
SWITCH_INPUT_VIA_STEP_MM = 1.1
# LED_5V goes down to its plane behind the split, clear of the sensor on H2.
LED_SUPPLY_VIAS = tuple(
    (x, y) for y in (-144.0, -142.8) for x in (-108.4, -107.2, -106.0, -104.8, -103.6)
)
# The enable line passes the switch's input capacitor on the left and in front.
SWITCH_ENABLE_COLUMN_X_MM, SWITCH_ENABLE_LANE_Y_MM = -110.4, -175.1
# The fault line changes sides beside its pull-up and in front of its pin.
FAULT_VIA_X_MM, FAULT_LANE_Y_MM, FAULT_RISE_Y_MM = -111.4, -175.1, -174.1

# --- Buffer ------------------------------------------------------------------
# Data and clock come up from the underside behind the resistors at the buffer inputs.
BUFFER_RISE_Y_MM = -164.6
# LED_5V for the buffer runs behind the lanes of the LED lines, then beside the buffer.
BUFFER_SUPPLY_LANE_Y_MM, BUFFER_SUPPLY_COLUMN_X_MM = -163.0, -118.9
BUFFER_SUPPLY_FRONT_Y_MM = -176.3
BUFFER_SUPPLY_COPPER_MM = 0.4
# The data output passes between the two rows of pins, in front of the clock output.
DATA_OUTPUT_LANE_Y_MM, DATA_OUTPUT_COLUMN_X_MM = -172.0, -131.6
# Data climbs outside the clock, as it does at every left turn of the chain.
FIRST_LINK_DATA_COLUMN_X_MM = -135.6


def led_supply_copper(board: Board) -> RouteStage:
    pads = StripPads(board)
    return joined(
        (
            _switch_supply(pads),
            _switch_control(pads),
            _fault_line(pads),
            _buffer_supply(pads),
            _buffer_inputs(pads),
            _first_link(board, pads),
        )
    )


def _switch_supply(pads: StripPads) -> RouteStage:
    """Input from the +5V plane, output through its pour to LED_5V, and the limit."""
    five_volts, limit = BoardNet.FIVE_VOLTS, BoardNet.LED_SWITCH_ILIM
    source = pads.on(Ref.LED_SWITCH_INPUT, five_volts)
    port = pads.port(Ref.LED_SWITCH, "input")
    y, step = SWITCH_INPUT_VIA_Y_MM, SWITCH_INPUT_VIA_STEP_MM
    rises = tuple((source.x + offset, y) for offset in (-step, 0, step))
    limit_port = pads.port(Ref.LED_SWITCH, "current_limit")
    resistor = pads.on(Ref.LED_SWITCH_LIMIT, limit)
    probe, output = pads.probe(LED_5V), pads.on(Ref.LED_SWITCH_OUTPUT, LED_5V)
    bulk = pads.on(Ref.LED_BULK, LED_5V)
    pour_x = max(x for x, _ in LED_5V_ON_TOP) - BULK_COPPER_MM
    capacitors = [
        pads.on(part, GROUND) for part in (Ref.LED_SWITCH_INPUT, Ref.LED_SWITCH_OUTPUT)
    ]
    grounds = [(pad.x, pad.y - CAPACITOR_VIA_MM) for pad in capacitors]
    return RouteStage(
        paths=(
            track(five_volts, TOP, *rises, width_mm=SUPPLY_COPPER_MM),
            track(
                five_volts,
                TOP,
                rises[1],
                (source.x, port[1]),
                port,
                width_mm=SUPPLY_COPPER_MM,
            ),
            track(limit, TOP, limit_port, (limit_port[0], resistor.y), resistor),
            track(LED_5V, TOP, output, (output.x, probe.y), probe, size=POWER_COPPER),
            track(LED_5V, TOP, (pour_x, bulk.y), bulk, width_mm=BULK_COPPER_MM),
            *(
                track(GROUND, TOP, pad, at, size=POWER_COPPER)
                for pad, at in zip(capacitors, grounds, strict=True)
            ),
        ),
        vias=(
            *(via(five_volts, at, POWER_COPPER) for at in rises),
            *(via(LED_5V, at, POWER_COPPER) for at in LED_SUPPLY_VIAS),
            *(via(GROUND, at, POWER_COPPER) for at in grounds),
        ),
    )


def _switch_control(pads: StripPads) -> RouteStage:
    """The Pi's enable line, through its series resistor to the switch."""
    line, enable = BoardNet.LED_EN, BoardNet.LED_SWITCH_EN
    lane, series = LED_LANES[HostSignal.LED_EN], pads.on(Ref.LED_ENABLE_SERIES, line)
    rise = (series.x, lane.rear_y_mm)
    pull_down = pads.on(Ref.LED_ENABLE_PULL_DOWN, enable)
    pin = pads.pin(Ref.LED_SWITCH, LedCurrentSwitchPin.ENABLE)
    column, front = SWITCH_ENABLE_COLUMN_X_MM, SWITCH_ENABLE_LANE_Y_MM
    return RouteStage(
        paths=(
            track(line, BOTTOM, (lane.end_x_mm, lane.rear_y_mm), rise),
            track(line, TOP, rise, series),
            track(
                enable,
                TOP,
                pads.on(Ref.LED_ENABLE_SERIES, enable),
                pull_down,
                (column, pull_down.y),
                (column, front),
                (pin.x, front),
                pin,
            ),
        ),
        vias=(via(line, rise),),
    )


def _fault_line(pads: StripPads) -> RouteStage:
    """From its pull-up to the Pi's line, and below the switch to its pin."""
    net, lane = BoardNet.LED_FAULT_N, LED_LANES[HostSignal.LED_FAULT_N]
    pull_up = pads.on(Ref.LED_FAULT_PULL_UP, net)
    pin = pads.pin(Ref.LED_SWITCH, LedCurrentSwitchPin.FAULT_N)
    beside, front = (FAULT_VIA_X_MM, pull_up.y), (pin.x, FAULT_RISE_Y_MM)
    start = (lane.end_x_mm, lane.rear_y_mm)
    aside = pull_up.y - FAULT_LANE_Y_MM
    return RouteStage(
        paths=(
            track(net, BOTTOM, *by_column(start, start[0], beside)),
            track(net, TOP, beside, pull_up),
            track(
                net,
                BOTTOM,
                beside,
                (beside[0] + aside, FAULT_LANE_Y_MM),
                (front[0], FAULT_LANE_Y_MM),
                front,
            ),
            track(net, TOP, front, pin),
        ),
        vias=(via(net, beside), via(net, front)),
    )


def _buffer_supply(pads: StripPads) -> RouteStage:
    """LED_5V from the switch's pour to the bypass capacitor first, then to the pins."""
    bypass = pads.on(Ref.LED_LEVEL_SHIFTER_BYPASS, LED_5V)
    pour_x = LED_SUPPLY_VIAS[0][0]
    lane, column = BUFFER_SUPPLY_LANE_Y_MM, BUFFER_SUPPLY_COLUMN_X_MM
    front = BUFFER_SUPPLY_FRONT_Y_MM
    supplies = [
        pads.pin(Ref.LED_LEVEL_SHIFTER, pin)
        for pin in (
            Ahct125Pin.SUPPLY,
            Ahct125Pin.BUFFER_4_OUTPUT_ENABLE,
            Ahct125Pin.BUFFER_3_OUTPUT_ENABLE,
        )
    ]
    bypass_ground = pads.on(Ref.LED_LEVEL_SHIFTER_BYPASS, GROUND)
    grounds = [
        bypass_ground,
        *(
            pads.pin(Ref.LED_LEVEL_SHIFTER, pin)
            for pin in (
                Ahct125Pin.BUFFER_1_OUTPUT_ENABLE,
                Ahct125Pin.BUFFER_2_OUTPUT_ENABLE,
                Ahct125Pin.GROUND,
                Ahct125Pin.BUFFER_3_INPUT,
                Ahct125Pin.BUFFER_4_INPUT,
            )
        ),
    ]
    vias = [(pad.x, pad.y + BUFFER_VIA_MM) for pad in grounds]
    width = BUFFER_SUPPLY_COPPER_MM
    return RouteStage(
        paths=(
            track(
                LED_5V,
                TOP,
                (pour_x, lane),
                (column, lane),
                (column, bypass.y),
                bypass,
                (bypass.x, front),
                (supplies[-1].x, front),
                supplies[-1],
                width_mm=width,
            ),
            *(
                track(LED_5V, TOP, (pin.x, front), pin, width_mm=width)
                for pin in supplies[:-1]
            ),
            *(
                track(GROUND, TOP, pad, at)
                for pad, at in zip(grounds, vias, strict=True)
            ),
        ),
        vias=tuple(via(GROUND, at) for at in vias),
    )


def _buffer_inputs(pads: StripPads) -> RouteStage:
    """Data and clock rise, then pass their resistors straight to the pins."""
    lines: list[RouteStage] = []
    for signal, resistor, line, behind, pin in (
        (
            HostSignal.LED_DATA,
            Ref.LED_DATA_BUFFER_SERIES,
            BoardNet.LED_DATA_R,
            BoardNet.LED_DATA_IN,
            Ahct125Pin.BUFFER_1_INPUT,
        ),
        (
            HostSignal.LED_CLK,
            Ref.LED_CLOCK_BUFFER_SERIES,
            BoardNet.LED_CLK_R,
            BoardNet.LED_CLK_IN,
            Ahct125Pin.BUFFER_2_INPUT,
        ),
    ):
        lane, start = LED_LANES[signal], pads.on(resistor, line)
        turn, rise = (start.x, lane.rear_y_mm), (start.x, BUFFER_RISE_Y_MM)
        paths = (
            track(line, BOTTOM, (lane.end_x_mm, lane.rear_y_mm), turn, rise),
            track(line, TOP, rise, start),
            track(
                behind,
                TOP,
                pads.on(resistor, behind),
                pads.pin(Ref.LED_LEVEL_SHIFTER, pin),
            ),
        )
        lines.append(RouteStage(paths, (via(line, rise),)))
    return joined(lines)


def _first_link(board: Board, pads: StripPads) -> RouteStage:
    """From the buffer through the two resistors and past the pull-downs to the first LED."""
    data, clock = BoardNet.LED_DATA_BUF, BoardNet.LED_CLK_BUF
    data_line, clock_line = BoardNet.LED_DATA_5V, BoardNet.LED_CLK_5V
    first = next(iter(board.leds.values()))
    data_in, clock_in = (
        pad_of(first, pin) for pin in (Sk9822Pin.DATA_IN, Sk9822Pin.CLOCK_IN)
    )
    data_out = pads.pin(Ref.LED_LEVEL_SHIFTER, Ahct125Pin.BUFFER_1_OUTPUT)
    clock_out = pads.pin(Ref.LED_LEVEL_SHIFTER, Ahct125Pin.BUFFER_2_OUTPUT)
    data_series = pads.on(Ref.LED_DATA_TERMINATION, data)
    clock_series = pads.on(Ref.LED_CLOCK_TERMINATION, clock)
    data_start = pads.on(Ref.LED_DATA_TERMINATION, data_line)
    clock_start = pads.on(Ref.LED_CLOCK_TERMINATION, clock_line)
    lane, turn = DATA_OUTPUT_LANE_Y_MM, DATA_OUTPUT_COLUMN_X_MM
    column = FIRST_LINK_DATA_COLUMN_X_MM
    return RouteStage(
        (
            track(clock, TOP, clock_out, (clock_out.x, clock_series.y), clock_series),
            track(
                data,
                TOP,
                data_out,
                (data_out.x, lane),
                (turn, lane),
                (turn, data_series.y),
                data_series,
            ),
            track(
                data_line, TOP, data_start, pads.on(Ref.LED_DATA_PULL_DOWN, data_line)
            ),
            track(
                data_line,
                TOP,
                data_start,
                (column, data_start.y),
                (column, data_in.y),
                data_in,
                size=POWER_COPPER,
            ),
            track(
                clock_line,
                TOP,
                clock_start,
                pads.on(Ref.LED_CLOCK_PULL_DOWN, clock_line),
                (clock_start.x, clock_in.y),
                clock_in,
                size=POWER_COPPER,
            ),
        )
    )
