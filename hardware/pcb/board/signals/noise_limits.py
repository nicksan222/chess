"""Who moves each line of the board, how firmly it is held, and how much noise it takes.

`crosstalk.py` needs this of every line, as a neighbour that switches and as a quiet line.
The noise that a receiver takes is the distance from the level it is given to the level
where it may see the other state.

Assumed, because no sheet says it: the strongest output and the fastest edge of every
driver, as in `clock_edges.py`. What the lines to the screen do to each other on the ribbon is
in `ribbon.py`. The MOSFETs in the touch bus are taken for resistors, so a disturbance on one
side counts for the input on the other side.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum, auto

from shared.dimensions import BOARD_SQUARES
from shared.electronics.references import ComponentReference as Ref

from ..nets import BoardNet, square_net
from ..power.contract import resistance
from ..power.spread import Spread, total
from .clock_edges import (
    BUFFER_INPUT,
    BUFFER_OUTPUT,
    LED_INPUT,
    MODULE_INPUT,
    PI_5_STRONG_OUTPUT,
    PI_INPUT,
    PI_OUTPUT,
    SCREEN_OUTPUT,
    Driver,
    Range,
    Receiver,
)
from .led_links import LED_OUTPUT, led_link_nets
from .levels.attached import (
    BACKLIGHT_LEVELS,
    MODULE_PULL_UP,
    TOUCH_BUS_LEVELS,
    TOUCH_BUS_SINK,
    TOUCH_INTERRUPT_SINK,
)
from .levels.chips import (
    BUS_LEVELS,
    EXPANDER_INPUT_LEVELS,
    EXPANDER_SINK,
    HALL_SENSOR_HIGH,
    LED_FAULT_SINK,
    LED_SWITCH_LEVELS,
    TOUCH_SHIFTER,
)
from .levels.lines import POWER_SETTINGS
from .levels.pins import ends
from .levels.raspberry_pi import PI_BUS_PULL_UP, PI_PULL_UP_OHMS

LOGIC_VOLTS = 3.3
SCREEN_VOLTS = 5.0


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
    """A line of the board. One without ``edges`` disturbs nobody.

    It moves only while the board starts, or far too slowly.
    """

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
# SDA and SCL of the TCA9554.
_BUS_LEVELS = BUS_LEVELS.at(LOGIC_VOLTS)
_SENSOR_LEVELS = EXPANDER_INPUT_LEVELS.at(LOGIC_VOLTS)
_LED_SWITCH_LEVELS = LED_SWITCH_LEVELS.at(LOGIC_VOLTS)
_BACKLIGHT_LEVELS = BACKLIGHT_LEVELS.at(LOGIC_VOLTS)
_MODULE_LEVELS = MODULE_INPUT.low_volts, MODULE_INPUT.high_volts

# --- Outputs ---------------------------------------------------------------------

# Clock and data of the screen and the sensor bus: a Pi 5 drives them hardest, and an older
# model holds them weakest.
_PI_FAST_OUTPUT = replace(
    PI_OUTPUT, ohms=(PI_5_STRONG_OUTPUT.ohms[0], PI_OUTPUT.ohms[1])
)
# A Hall sensor drives high a little weaker than low.
_SENSOR_OUTPUT = replace(PI_OUTPUT, ohms=(PI_OUTPUT.ohms[0], HALL_SENSOR_HIGH.ohms[1]))
_EXPANDER_SINK = Sink(End.FAR, EXPANDER_SINK.ohms[1], PI_INPUT.low_volts)
_PI_SINK = Sink(End.PI, PI_OUTPUT.ohms[1], _BUS_LEVELS[0])
_INTERRUPT_SINK = Sink(End.FAR, TOUCH_INTERRUPT_SINK.ohms[1], PI_INPUT.low_volts)
_LED_FAULT_SINK = Sink(End.FAR, LED_FAULT_SINK.ohms[1], PI_INPUT.low_volts)


def _driven(
    driver: Driver,
    levels: Range,
    *,
    series: Spread | None = None,
    end: End = End.PI,
    quiet: bool = False,
) -> Signal:
    """A line whose output drives it both high and low, behind its series resistor."""
    series = series or Spread.exactly(0.0)
    held = driver.ohms[1] + series.maximum
    low, high = levels
    return Signal(
        driver.volts,
        driver.ohms[0] + series.minimum,
        (end,),
        () if quiet else (Edge.RISING, Edge.FALLING),
        (
            Level(end, held, Edge.RISING, low),
            Level(end, held, Edge.FALLING, driver.volts - high),
        ),
    )


def _pulled_up(
    pull_up_ohms: Range,
    pull_up_at: End,
    high_volts: float,
    *sinks: Sink,
    strongest: Driver = PI_OUTPUT,
    quiet: bool = False,
) -> Signal:
    """A line that rises through a resistor, far too slowly to disturb another one."""
    strongest_ohms, weakest_ohms = pull_up_ohms
    lows = tuple(
        Level(
            sink.end,
            sink.weakest_ohms,
            Edge.RISING,
            sink.low_volts - LOGIC_VOLTS * sink.weakest_ohms / strongest_ohms,
        )
        for sink in sinks
    )
    high = Level(pull_up_at, weakest_ohms, Edge.FALLING, LOGIC_VOLTS - high_volts)
    return Signal(
        LOGIC_VOLTS,
        strongest.ohms[0],
        tuple(sink.end for sink in sinks),
        () if quiet else (Edge.FALLING,),
        (*lows, high),
    )


def _levels(receiver: Receiver) -> Range:
    return receiver.low_volts, receiver.high_volts


def _touch_bus(
    pi_side: BoardNet,
    between: BoardNet,
    screen_side: BoardNet,
    pull_up: Spread,
    series: Spread,
) -> dict[BoardNet, Signal]:
    """One line of the touch bus: before its resistor, behind it, and behind its MOSFET.

    The Pi or the touch controller pulls it low through everything between them. The board has
    one of the three pull-ups, and the module has the others, to 3.3 V and to 5 V.
    """
    low_volts, high_volts = TOUCH_BUS_LEVELS.at(LOGIC_VOLTS)
    way = series.maximum + TOUCH_SHIFTER.ohms[1]
    lift = LOGIC_VOLTS / pull_up.minimum
    module_lift = (LOGIC_VOLTS + SCREEN_VOLTS) / MODULE_PULL_UP.minimum
    pi, screen = _PI_SINK.weakest_ohms, TOUCH_BUS_SINK.ohms[1]
    # What the pull-ups leave of the level that the listener at the other end accepts.
    from_pi = low_volts - (lift + module_lift) * pi - module_lift * way
    from_screen = PI_INPUT.low_volts - (lift + module_lift) * screen - lift * way

    def signal(
        to_pi: float, to_screen: float, volts: float, most_volts: float
    ) -> Signal:
        return Signal(
            volts,
            PI_OUTPUT.ohms[0],
            (End.PI, End.FAR),
            (Edge.FALLING,),
            (
                Level(End.PI, pi + to_pi, Edge.RISING, from_pi),
                Level(End.FAR, screen + to_screen, Edge.RISING, from_screen),
                Level(End.FAR, pull_up.maximum, Edge.FALLING, volts - most_volts),
            ),
        )

    return {
        pi_side: signal(0.0, way, LOGIC_VOLTS, _PI_LEVELS[1]),
        between: signal(
            series.maximum, TOUCH_SHIFTER.ohms[1], LOGIC_VOLTS, _PI_LEVELS[1]
        ),
        screen_side: signal(way, 0.0, SCREEN_VOLTS, high_volts),
    }


# --- The lines of this board --------------------------------------------------

_SCREEN = _driven(PI_OUTPUT, _MODULE_LEVELS)
_SCREEN_PICTURE = _driven(_PI_FAST_OUTPUT, _MODULE_LEVELS)
_SCREEN_RESET = _driven(PI_OUTPUT, _MODULE_LEVELS, quiet=True)


def _at_the_ribbon(
    *resistors: Ref,
    driver: Driver = PI_OUTPUT,
    levels: Range = _MODULE_LEVELS,
    quiet: bool = False,
) -> Signal:
    """A line to the screen behind its last resistor."""
    series = total(*map(resistance, resistors))
    return _driven(driver, levels, series=series, quiet=quiet)


_LED_BUFFER = _driven(PI_OUTPUT, _levels(BUFFER_INPUT))
_FIRST_LED = _driven(BUFFER_OUTPUT, _levels(LED_INPUT))

SIGNALS: dict[BoardNet, Signal] = {
    BoardNet.I2C_SDA: _pulled_up(
        ends(PI_BUS_PULL_UP),
        End.PI,
        _BUS_LEVELS[1],
        _PI_SINK,
        _EXPANDER_SINK,
        strongest=_PI_FAST_OUTPUT,
    ),
    BoardNet.I2C_SCL: _pulled_up(
        ends(PI_BUS_PULL_UP),
        End.PI,
        _BUS_LEVELS[1],
        _PI_SINK,
        strongest=_PI_FAST_OUTPUT,
    ),
    **_touch_bus(
        BoardNet.TOUCH_SDA,
        BoardNet.TOUCH_SDA_CABLE,
        BoardNet.TOUCH_SDA_5V,
        resistance(Ref.TOUCH_SDA_PULL_UP),
        resistance(Ref.TOUCH_SDA_SERIES),
    ),
    **_touch_bus(
        BoardNet.TOUCH_SCL,
        BoardNet.TOUCH_SCL_CABLE,
        BoardNet.TOUCH_SCL_5V,
        resistance(Ref.TOUCH_SCL_PULL_UP),
        resistance(Ref.TOUCH_SCL_SERIES),
    ),
    BoardNet.TOUCH_INT_N: _pulled_up(
        PI_PULL_UP_OHMS,
        End.PI,
        _PI_LEVELS[1],
        replace(
            _INTERRUPT_SINK,
            weakest_ohms=_INTERRUPT_SINK.weakest_ohms
            + resistance(Ref.TOUCH_INTERRUPT_SERIES).maximum,
        ),
    ),
    BoardNet.TOUCH_INT_N_CABLE: _pulled_up(
        PI_PULL_UP_OHMS, End.PI, _PI_LEVELS[1], _INTERRUPT_SINK
    ),
    BoardNet.TOUCH_RST_N: _SCREEN_RESET,
    BoardNet.TOUCH_RST_N_CABLE: _at_the_ribbon(Ref.TOUCH_RESET_SERIES, quiet=True),
    BoardNet.LCD_RST_N: _SCREEN_RESET,
    BoardNet.LCD_RST_N_CABLE: _at_the_ribbon(Ref.DISPLAY_RESET_SERIES, quiet=True),
    BoardNet.LCD_CS_N: _SCREEN,
    BoardNet.LCD_CS_N_CABLE: _at_the_ribbon(Ref.DISPLAY_SELECT_SERIES),
    BoardNet.LCD_DC: _SCREEN,
    BoardNet.LCD_DC_CABLE: _at_the_ribbon(Ref.DISPLAY_COMMAND_SERIES),
    BoardNet.LCD_SCLK: _SCREEN_PICTURE,
    BoardNet.LCD_SCLK_R: _at_the_ribbon(
        Ref.DISPLAY_CLOCK_SERIES, driver=_PI_FAST_OUTPUT
    ),
    BoardNet.LCD_SCLK_CABLE: _at_the_ribbon(
        Ref.DISPLAY_CLOCK_SERIES,
        Ref.DISPLAY_CLOCK_CABLE_SERIES,
        driver=_PI_FAST_OUTPUT,
    ),
    BoardNet.LCD_MOSI: _SCREEN_PICTURE,
    BoardNet.LCD_MOSI_R: _at_the_ribbon(
        Ref.DISPLAY_DATA_SERIES, driver=_PI_FAST_OUTPUT
    ),
    BoardNet.LCD_MOSI_CABLE: _at_the_ribbon(
        Ref.DISPLAY_DATA_SERIES,
        Ref.DISPLAY_DATA_CABLE_SERIES,
        driver=_PI_FAST_OUTPUT,
    ),
    BoardNet.LCD_MISO: _driven(
        SCREEN_OUTPUT,
        _PI_LEVELS,
        series=resistance(Ref.DISPLAY_ANSWER_SERIES),
        end=End.FAR,
    ),
    BoardNet.LCD_MISO_CABLE: _driven(SCREEN_OUTPUT, _PI_LEVELS, end=End.FAR),
    BoardNet.LCD_BL_PWM: _driven(PI_OUTPUT, _BACKLIGHT_LEVELS),
    # Its capacitor makes it too slow to disturb another line.
    BoardNet.LCD_BL_PWM_CABLE: _at_the_ribbon(
        Ref.BACKLIGHT_SERIES, levels=_BACKLIGHT_LEVELS, quiet=True
    ),
    BoardNet.LED_EN: _driven(PI_OUTPUT, _LED_SWITCH_LEVELS, quiet=True),
    BoardNet.LED_FAULT_N: _pulled_up(
        ends(resistance(Ref.LED_FAULT_PULL_UP)),
        End.FAR,
        _PI_LEVELS[1],
        _LED_FAULT_SINK,
        quiet=True,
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

# The enable pin of the LED switch has logic levels, but it moves as rarely as the others.
SETTINGS = (*POWER_SETTINGS, BoardNet.LED_SWITCH_EN)

# Neighbours that stand still whenever a line is read. The select lines of the screen move
# only between transfers. Data of an I2C bus is read long before its clock falls, and the
# expanders ignore what lasts less than 50 ns after that (SCPS233E 5.6).
_SCREEN_SELECTS = (
    BoardNet.LCD_CS_N,
    BoardNet.LCD_CS_N_CABLE,
    BoardNet.LCD_DC,
    BoardNet.LCD_DC_CABLE,
)
_TOUCH_CLOCK = (BoardNet.TOUCH_SCL, BoardNet.TOUCH_SCL_CABLE, BoardNet.TOUCH_SCL_5V)
STILL_WHILE_READ = {
    BoardNet.LCD_MOSI_R: _SCREEN_SELECTS,
    BoardNet.LCD_MOSI_CABLE: _SCREEN_SELECTS,
    BoardNet.LCD_MISO: _SCREEN_SELECTS,
    BoardNet.LCD_MISO_CABLE: _SCREEN_SELECTS,
    BoardNet.I2C_SDA: (BoardNet.I2C_SCL,),
    BoardNet.TOUCH_SDA: _TOUCH_CLOCK,
    BoardNet.TOUCH_SDA_CABLE: _TOUCH_CLOCK,
    BoardNet.TOUCH_SDA_5V: _TOUCH_CLOCK,
}
