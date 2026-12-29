"""Who moves each line of the board, how firmly it is held, and how much noise it takes.

`crosstalk.py` needs this of every line, as a neighbour that switches and as a quiet line.
The noise that a receiver takes is the distance from the level it is given to the level
where it may see the other state.

Assumed, because no sheet says it: the strongest output and the fastest edge of every
driver, as in `clock_edges.py`. The level shifter on the screen module is taken for a wire.
A disturbance on one side then counts for the input on the other side, and the module
drives its own lines like the Pi. Its pull-ups, which would help, are left out.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum, auto

from shared.dimensions import BOARD_SQUARES
from shared.electronics.references import ComponentReference as Ref

from ..copper_checks import PI_PULL_UP
from ..nets import BoardNet, square_net
from ..power.contract import resistance
from ..power.spread import Spread, total
from .clock_edges import (
    BUFFER_INPUT,
    BUFFER_OUTPUT,
    LED_INPUT,
    PI_INPUT,
    PI_OUTPUT,
    SHIFTER_OUTPUT,
    Driver,
    Range,
    Receiver,
)
from .led_links import LED_OUTPUT, led_link_nets
from .levels.attached import BACKLIGHT_LEVELS
from .levels.chips import (
    BUS_LEVELS,
    EXPANDER_INPUT_LEVELS,
    EXPANDER_SINK,
    HALL_SENSOR_HIGH,
    LED_FAULT_SINK,
    LED_SWITCH_LEVELS,
)

LOGIC_VOLTS = 3.3


class End(Enum):
    """The Pi is at one end of its lines, and at one end of the strip."""

    PI = auto()
    FAR = auto()


class Edge(Enum):
    """The direction of a change, as a sign."""

    RISING = 1
    FALLING = -1


@dataclass(frozen=True)
class Level:
    """One state of a quiet line: what holds it, and the noise that its receiver takes."""

    held_at: End
    ohms: float
    # In this direction lies the other state.
    towards: Edge
    most_noise_volts: float


@dataclass(frozen=True)
class Signal:
    """A line of the board. One without ``edges`` only moves while the board starts."""

    volts: float
    strongest_ohms: float
    driven_at: tuple[End, ...]
    edges: tuple[Edge, ...]
    levels: tuple[Level, ...]


@dataclass(frozen=True)
class Sink:
    """A chip that pulls an open line low, and the highest low level of who listens."""

    end: End
    weakest_ohms: float
    low_volts: float


# --- Levels --------------------------------------------------------------------
# The tables in `levels` name the source of each value.

_PI_LEVELS = PI_INPUT.low_volts, PI_INPUT.high_volts
# SDA and SCL of the TCA9554. The ST7796S reads the same levels (V1.0, page 48).
_BUS_LEVELS = BUS_LEVELS.at(LOGIC_VOLTS)
_SENSOR_LEVELS = EXPANDER_INPUT_LEVELS.at(LOGIC_VOLTS)
_LED_SWITCH_LEVELS = LED_SWITCH_LEVELS.at(LOGIC_VOLTS)
_BACKLIGHT_LEVELS = BACKLIGHT_LEVELS.at(LOGIC_VOLTS)

# --- Outputs ---------------------------------------------------------------------

# A Hall sensor drives high a little weaker than low.
_SENSOR_OUTPUT = replace(PI_OUTPUT, ohms=(PI_OUTPUT.ohms[0], HALL_SENSOR_HIGH.ohms[1]))
_EXPANDER_SINK = Sink(End.FAR, EXPANDER_SINK.ohms[1], PI_INPUT.low_volts)
# Raspberry Pi 4B, the weakest model, online documentation: 0.4 V at 4 mA. `clock_edges.py`
# says what its data sheet has.
_PI_SINK = Sink(End.PI, 0.4 / 4e-3, _BUS_LEVELS[0])
_MODULE_SINK = Sink(End.FAR, SHIFTER_OUTPUT.ohms[1], PI_INPUT.low_volts)
_LED_FAULT_SINK = Sink(End.FAR, LED_FAULT_SINK.ohms[1], PI_INPUT.low_volts)
# What the Pi 4B switches on inside its inputs, the widest range of all models.
_PI_WEAK_PULL_UP = Spread(18e3, 47e3, 73e3)


def _driven(
    driver: Driver,
    levels: Range,
    *,
    series: Spread | None = None,
    end: End = End.PI,
    starts_only: bool = False,
) -> Signal:
    """A line whose output drives it both high and low, behind its series resistor."""
    series = series or Spread.exactly(0.0)
    held = driver.ohms[1] + series.maximum
    low, high = levels
    return Signal(
        driver.volts,
        driver.ohms[0] + series.minimum,
        (end,),
        () if starts_only else (Edge.RISING, Edge.FALLING),
        (
            Level(end, held, Edge.RISING, low),
            Level(end, held, Edge.FALLING, driver.volts - high),
        ),
    )


def _pulled_up(
    pull_up: Spread,
    pull_up_at: End,
    high_volts: float,
    *sinks: Sink,
    starts_only: bool = False,
) -> Signal:
    """A line that rises through a resistor, far too slowly to disturb another one."""
    lows = tuple(
        Level(
            sink.end,
            sink.weakest_ohms,
            Edge.RISING,
            sink.low_volts - LOGIC_VOLTS * sink.weakest_ohms / pull_up.minimum,
        )
        for sink in sinks
    )
    high = Level(pull_up_at, pull_up.maximum, Edge.FALLING, LOGIC_VOLTS - high_volts)
    return Signal(
        LOGIC_VOLTS,
        PI_OUTPUT.ohms[0],
        tuple(sink.end for sink in sinks),
        () if starts_only else (Edge.FALLING,),
        (*lows, high),
    )


def _levels(receiver: Receiver) -> Range:
    return receiver.low_volts, receiver.high_volts


# --- The lines of this board --------------------------------------------------

_TOUCH_PULL_UP = resistance(Ref.TOUCH_SDA_PULL_UP)
_SCREEN = _driven(PI_OUTPUT, _BUS_LEVELS)
_SCREEN_RESET = _driven(PI_OUTPUT, _BUS_LEVELS, starts_only=True)
_LED_BUFFER = _driven(PI_OUTPUT, _levels(BUFFER_INPUT))
_FIRST_LED = _driven(BUFFER_OUTPUT, _levels(LED_INPUT))

SIGNALS: dict[BoardNet, Signal] = {
    BoardNet.I2C_SDA: _pulled_up(
        PI_PULL_UP, End.PI, _BUS_LEVELS[1], _PI_SINK, _EXPANDER_SINK
    ),
    BoardNet.I2C_SCL: _pulled_up(PI_PULL_UP, End.PI, _BUS_LEVELS[1], _PI_SINK),
    BoardNet.TOUCH_SDA: _pulled_up(
        _TOUCH_PULL_UP, End.FAR, _BUS_LEVELS[1], _PI_SINK, _MODULE_SINK
    ),
    BoardNet.TOUCH_SCL: _pulled_up(_TOUCH_PULL_UP, End.FAR, _BUS_LEVELS[1], _PI_SINK),
    BoardNet.TOUCH_INT_N: _pulled_up(
        _PI_WEAK_PULL_UP, End.PI, _PI_LEVELS[1], _MODULE_SINK
    ),
    BoardNet.TOUCH_RST_N: _SCREEN_RESET,
    BoardNet.LCD_RST_N: _SCREEN_RESET,
    BoardNet.LCD_CS_N: _SCREEN,
    BoardNet.LCD_DC: _SCREEN,
    BoardNet.LCD_SCLK: _SCREEN,
    BoardNet.LCD_SCLK_R: _driven(
        PI_OUTPUT, _BUS_LEVELS, series=resistance(Ref.DISPLAY_CLOCK_SERIES)
    ),
    BoardNet.LCD_SCLK_CABLE: _driven(
        PI_OUTPUT,
        _BUS_LEVELS,
        series=total(
            resistance(Ref.DISPLAY_CLOCK_SERIES),
            resistance(Ref.DISPLAY_CLOCK_CABLE_SERIES),
        ),
    ),
    BoardNet.LCD_MOSI: _SCREEN,
    BoardNet.LCD_MOSI_R: _driven(
        PI_OUTPUT, _BUS_LEVELS, series=resistance(Ref.DISPLAY_DATA_SERIES)
    ),
    BoardNet.LCD_MOSI_CABLE: _driven(
        PI_OUTPUT,
        _BUS_LEVELS,
        series=total(
            resistance(Ref.DISPLAY_DATA_SERIES),
            resistance(Ref.DISPLAY_DATA_CABLE_SERIES),
        ),
    ),
    BoardNet.LCD_MISO: _driven(SHIFTER_OUTPUT, _PI_LEVELS, end=End.FAR),
    BoardNet.LCD_BL_PWM: _driven(PI_OUTPUT, _BACKLIGHT_LEVELS),
    BoardNet.LED_EN: _driven(PI_OUTPUT, _LED_SWITCH_LEVELS, starts_only=True),
    BoardNet.LED_FAULT_N: _pulled_up(
        resistance(Ref.LED_FAULT_PULL_UP),
        End.FAR,
        _PI_LEVELS[1],
        _LED_FAULT_SINK,
        starts_only=True,
    ),
    BoardNet.LED_CLK: _LED_BUFFER,
    BoardNet.LED_CLK_R: _driven(
        PI_OUTPUT, _levels(BUFFER_INPUT), series=resistance(Ref.LED_CLOCK_HOST_SERIES)
    ),
    BoardNet.LED_CLK_IN: _driven(
        PI_OUTPUT,
        _levels(BUFFER_INPUT),
        series=total(
            resistance(Ref.LED_CLOCK_HOST_SERIES),
            resistance(Ref.LED_CLOCK_BUFFER_SERIES),
        ),
    ),
    BoardNet.LED_DATA: _LED_BUFFER,
    BoardNet.LED_DATA_R: _driven(
        PI_OUTPUT, _levels(BUFFER_INPUT), series=resistance(Ref.LED_DATA_HOST_SERIES)
    ),
    BoardNet.LED_DATA_IN: _driven(
        PI_OUTPUT,
        _levels(BUFFER_INPUT),
        series=total(
            resistance(Ref.LED_DATA_HOST_SERIES),
            resistance(Ref.LED_DATA_BUFFER_SERIES),
        ),
    ),
    BoardNet.LED_CLK_BUF: _FIRST_LED,
    BoardNet.LED_CLK_5V: _driven(
        BUFFER_OUTPUT, _levels(LED_INPUT), series=resistance(Ref.LED_CLOCK_TERMINATION)
    ),
    BoardNet.LED_DATA_BUF: _FIRST_LED,
    BoardNet.LED_DATA_5V: _driven(
        BUFFER_OUTPUT, _levels(LED_INPUT), series=resistance(Ref.LED_DATA_TERMINATION)
    ),
    # What is plugged into the serial console is not known. Assumed: it works like a Pi.
    BoardNet.UART_TX: _driven(PI_OUTPUT, _PI_LEVELS),
    BoardNet.UART_RX_R: _driven(PI_OUTPUT, _PI_LEVELS, end=End.FAR),
    BoardNet.UART_RX: _driven(
        PI_OUTPUT,
        _PI_LEVELS,
        series=resistance(Ref.CONSOLE_RECEIVE_SERIES),
        end=End.FAR,
    ),
    **{
        square_net(square.position): _driven(
            _SENSOR_OUTPUT, _SENSOR_LEVELS, end=End.FAR
        )
        for square in BOARD_SQUARES.led_chain
    },
    # The resistors of the turns hold these lines at 57 ohm more at most. That is left out,
    # because the noise between LEDs is a twentieth of what they take.
    **{net: _driven(LED_OUTPUT, _levels(LED_INPUT)) for net in led_link_nets()},
}

# These set how the power parts work or tell their state, and none of them moves fast. The
# first one moves only while a cable is plugged in.
SETTINGS = (
    BoardNet.INPUT_DAMPING,
    BoardNet.USB_CC1,
    BoardNet.USB_CC2,
    BoardNet.ROCKER_SUPPLY,
    BoardNet.ROCKER_ON,
    BoardNet.EFUSE_EN,
    BoardNet.EFUSE_OVLO,
    BoardNet.EFUSE_FAULT_N,
    BoardNet.EFUSE_DVDT,
    BoardNet.EFUSE_ILM,
    BoardNet.EFUSE_ITIMER,
    BoardNet.LED_SWITCH_EN,
    BoardNet.LED_SWITCH_ILIM,
)

# Neighbours that stand still whenever a line is read. The select lines of the screen move
# only between transfers. Data of an I2C bus is read long before its clock falls, and the
# expanders ignore what lasts less than 50 ns after that (SCPS233E 5.6).
STILL_WHILE_READ = {
    BoardNet.LCD_MOSI_R: (BoardNet.LCD_CS_N, BoardNet.LCD_DC),
    BoardNet.LCD_MOSI_CABLE: (BoardNet.LCD_CS_N, BoardNet.LCD_DC),
    BoardNet.LCD_MISO: (BoardNet.LCD_CS_N, BoardNet.LCD_DC),
    BoardNet.I2C_SDA: (BoardNet.I2C_SCL,),
    BoardNet.TOUCH_SDA: (BoardNet.TOUCH_SCL,),
}
