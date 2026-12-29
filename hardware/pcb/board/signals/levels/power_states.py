"""The situations in which the levels must be right: which supplies are up, and who talks."""

from collections.abc import Mapping
from dataclasses import dataclass

from pcb.board.nets import BoardNet
from pcb.board.power.supply import (
    HIGHEST_AT_PLUG,
    LOWEST_BEHIND_CABLE,
    PI_3B_PEAK_AMPS,
    rail_voltages,
)
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

from .attached import ADAPTER_SUPPLY
from .pins import Range, within

_FIVE_VOLTS = BoardNet.FIVE_VOLTS.label
_LED_5V = BoardNet.LED_5V.label
_THREE_VOLTS_THREE = BoardNet.THREE_VOLTS_THREE.label

# At the Pi, from the weakest supply at the lowest point of its ripple with the largest load, to
# the strongest supply without any loss.
_FIVE_VOLT_RANGE = (
    rail_voltages(
        LOWEST_BEHIND_CABLE.ripple_trough, PI_3B_PEAK_AMPS, LED_FRAME_AMPS_MAX
    ).pi,
    HIGHEST_AT_PLUG.volts,
)
# Below 4.5 V the LEDs and their buffer are outside their data sheets, whatever the lines do.
_LED_RANGE = (4.5, _FIVE_VOLT_RANGE[1])
# The Compute Module 4 holds its 3.3 V within 2.5 %. No document says so for the models that
# fit this board, so twice as much is assumed.
_THREE_VOLT_RANGE = within(3.3, 0.05)
# The regulator inside a CP2102 (rev. 1.2, page 14), and a 5 V adapter that is used by mistake.
_ADAPTER_RANGE = (3.0, 3.6)
_WRONG_ADAPTER_RANGE = (3.0, 5.25)


@dataclass(frozen=True, eq=False)
class PowerState:
    """One situation. A rail without an entry in ``rails`` has no voltage."""

    name: str
    rails: Mapping[str, Range]
    firmware_runs: bool = False
    screen: bool = True
    adapter: bool = False
    # Nets that need no valid level while nothing drives them. The reasons are given below.
    unread: frozenset[str] = frozenset()


def _labels(*nets: BoardNet) -> frozenset[str]:
    return frozenset(net.label for net in nets)


# Nobody sends to the Pi without an adapter, and its console has no login.
_SILENT_CONSOLE = _labels(BoardNet.UART_RX)
# The firmware resets the panel and the touch controller before it talks to them, so what they
# see earlier is lost.
_SCREEN_BUSES = _labels(
    BoardNet.LCD_SCLK_CABLE,
    BoardNet.LCD_MOSI_CABLE,
    BoardNet.LCD_DC,
    BoardNet.LCD_CS_N,
    BoardNet.TOUCH_SDA,
    BoardNet.TOUCH_SCL,
)
# Without a screen the Pi reads zeros where the panel would answer, and reports it as broken.
_PANEL_ANSWER = _labels(BoardNet.LCD_MISO)
# A Pi without power sends nothing.
_CONSOLE_OUTPUT = _labels(BoardNet.UART_TX)

_LOGIC_UP = {_FIVE_VOLTS: _FIVE_VOLT_RANGE, _THREE_VOLTS_THREE: _THREE_VOLT_RANGE}
_ALL_UP = {**_LOGIC_UP, _LED_5V: _LED_RANGE}

OFF = PowerState("off", {})
STARTING = PowerState("5 V up, 3.3 V not yet", {_FIVE_VOLTS: _FIVE_VOLT_RANGE})
PI_IN_RESET = PowerState("Pi in reset", _LOGIC_UP, unread=_SCREEN_BUSES)
LEDS_OFF = PowerState(
    "running, LEDs off",
    _LOGIC_UP,
    firmware_runs=True,
    unread=_SILENT_CONSOLE,
)
RUNNING = PowerState("running", _ALL_UP, firmware_runs=True, unread=_SILENT_CONSOLE)
WITHOUT_SCREEN = PowerState(
    "running, screen unplugged",
    _ALL_UP,
    firmware_runs=True,
    screen=False,
    unread=_SILENT_CONSOLE | _PANEL_ANSWER,
)
WITH_ADAPTER = PowerState(
    "running, serial adapter attached",
    {**_ALL_UP, ADAPTER_SUPPLY: _ADAPTER_RANGE},
    firmware_runs=True,
    adapter=True,
)
OFF_WITH_ADAPTER = PowerState(
    "off, serial adapter attached",
    {ADAPTER_SUPPLY: _WRONG_ADAPTER_RANGE},
    adapter=True,
    unread=_CONSOLE_OUTPUT,
)

POWER_STATES = (
    OFF,
    STARTING,
    PI_IN_RESET,
    LEDS_OFF,
    RUNNING,
    WITHOUT_SCREEN,
    WITH_ADAPTER,
    OFF_WITH_ADAPTER,
)
