"""The situations in which the levels must be right: which supplies are up, and who talks."""

from collections.abc import Mapping
from dataclasses import dataclass

from pcb.board.nets import BoardNet
from pcb.board.power.supply import (
    DISPLAY_AMPS,
    HIGHEST_AT_PLUG,
    LOWEST_BEHIND_CABLE,
    PI_3B_PEAK_AMPS,
    rail_voltages,
)
from shared.components.screen_fuse import SCREEN_FUSE_OHMS
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

from .attached import ADAPTER_SUPPLY, SCREEN_SUPPLY
from .pins import Range, within

_FIVE_VOLTS = BoardNet.FIVE_VOLTS.label
_SCREEN_5V = BoardNet.SCREEN_5V.label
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
# Behind the fuse of the screen, with the most resistance that one of the named fuses has.
_SCREEN_5V_RANGE = (
    _FIVE_VOLT_RANGE[0] - SCREEN_FUSE_OHMS[1] * DISPLAY_AMPS,
    _FIVE_VOLT_RANGE[1],
)
# Below 4.5 V the LEDs and their buffer are outside their data sheets, whatever the lines do.
_LED_RANGE = (4.5, _FIVE_VOLT_RANGE[1])
# The Compute Module 4 holds its 3.3 V within 2.5 %. No document says so for the models that
# fit this board, so twice as much is assumed.
_THREE_VOLT_RANGE = within(3.3, 0.05)
# The regulator of the screen module, for which no document states the maker. The same range is
# assumed.
_SCREEN_RANGE = within(3.3, 0.05)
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
# The firmware resets the panel before it talks to it, so what the panel sees earlier is lost.
_SCREEN_BUS = _labels(
    BoardNet.LCD_SCLK_CABLE,
    BoardNet.LCD_MOSI_CABLE,
    BoardNet.LCD_DC_CABLE,
    BoardNet.LCD_CS_N_CABLE,
)
_SCREEN_RESETS = _labels(BoardNet.LCD_RST_N_CABLE, BoardNet.TOUCH_RST_N_CABLE)
# Without a screen the Pi reads zeros where the panel would answer, and reports it as broken.
_PANEL_ANSWER = _labels(BoardNet.LCD_MISO)
# Without its supply the screen holds its touch bus down, and nobody answers on it.
_DEAD_TOUCH_BUS = _labels(BoardNet.TOUCH_SDA, BoardNet.TOUCH_SCL)
# A Pi without power sends nothing.
_CONSOLE_OUTPUT = _labels(BoardNet.UART_TX)

_SCREEN_UP = {_SCREEN_5V: _SCREEN_5V_RANGE, SCREEN_SUPPLY: _SCREEN_RANGE}
_BOARD_UP = {_FIVE_VOLTS: _FIVE_VOLT_RANGE, _THREE_VOLTS_THREE: _THREE_VOLT_RANGE}
_LOGIC_UP = {**_BOARD_UP, **_SCREEN_UP}
_ALL_UP = {**_LOGIC_UP, _LED_5V: _LED_RANGE}

OFF = PowerState("off", {})
# Also a Pi that was shut down: it keeps its 5 V and switches its 3.3 V off, while the screen
# still runs.
STARTING = PowerState(
    "5 V up, 3.3 V not yet",
    {_FIVE_VOLTS: _FIVE_VOLT_RANGE, **_SCREEN_UP},
    unread=_SCREEN_BUS | _SCREEN_RESETS,
)
PI_IN_RESET = PowerState("Pi in reset", _LOGIC_UP, unread=_SCREEN_BUS)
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
# Its fuse is open or has tripped, or the wire of its supply is broken.
SCREEN_WITHOUT_SUPPLY = PowerState(
    "running, screen without its 5 V",
    {**_BOARD_UP, _LED_5V: _LED_RANGE},
    firmware_runs=True,
    unread=_SILENT_CONSOLE | _PANEL_ANSWER | _DEAD_TOUCH_BUS,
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
    SCREEN_WITHOUT_SUPPLY,
    WITH_ADAPTER,
    OFF_WITH_ADAPTER,
)
