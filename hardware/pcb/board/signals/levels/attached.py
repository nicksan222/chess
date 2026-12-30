"""What else plugs into the board: the screen module and a serial adapter.

Their pins are described as in `chips`, numbered as on the board's connector. What none of
their documents states is an estimate and says so.
"""

from pcb.board.nets import BoardNet
from pcb.board.power.spread import Spread

from .pins import Chip, Drive, Level, Pin, Pull, Reads, ends

# MSP3526, schematic of 2023-03-27. A regulator on the module makes 3.3 V from the 5 V of the
# board, and all chips on it run from that. The comments call the parts of the module by their
# names in that schematic. This board uses some of the same names for other parts.
SCREEN_SUPPLY = "screen 3.3 V"
_SCREEN_5V = BoardNet.SCREEN_5V.label
# Each pull-up on the lines of the module. Assumed: its tolerance.
MODULE_PULL_UP = Spread.within(10e3, 0.05)
_PULL_UP_OHMS = ends(MODULE_PULL_UP)

# U2 of the module, a 74LVC245A: Nexperia Rev. 13, ratings page 4, levels page 5 and leakage
# page 6, for a supply of 2.7 to 3.6 V. Its inputs take the same voltage without a supply.
MODULE_BUFFER_LEVELS = Reads(Level(0.8), Level(2.0))
MODULE_BUFFER_MOST_VOLTS = 6.5
_BUFFER_INPUT = Pin(
    reads=MODULE_BUFFER_LEVELS,
    leakage_amps=10e-6,
    survives_volts=Level(MODULE_BUFFER_MOST_VOLTS),
)
# Q1 of the module, a BSS138 with a pull-up at its gate, switches the backlight. onsemi
# BSS138LT1/D: its gate survives 20 V (page 1). It starts to conduct at 0.5 to 1.5 V, and at
# 2.75 V it is sure to carry 0.2 A with 10 ohm (page 2). By the square law of a MOSFET, both
# together make it carry the 95 mA of the backlight from 2.3 V on.
BACKLIGHT_LEVELS = Reads(Level(0.5), Level(2.3))
_BACKLIGHT = Pin(
    reads=BACKLIGHT_LEVELS,
    pulls=(Pull(_PULL_UP_OHMS, _PULL_UP_OHMS),),
    survives_volts=Level(20.0),
)
# Two outputs come straight from the chips. The panel is an ST7796S or an ST7796U, and only the
# first has a public sheet: it survives 0.5 V beyond its supply (ST7796S V1.0, page 46). The
# FT6336U has no rating for its pins, so 0.3 V is assumed for both. Chosen: what may flow into
# them without a supply.
_CHIP_SURVIVES = Level(0.3, of_supply=1)
_CHIP_ABSORBS_AMPS = 1e-3
# ST7796S V1.0, page 48: 0.8 and 0.2 of the supply at 1 mA.
_PANEL_ANSWER = Pin(
    drives_low=Drive(0.2 * 3.3, 1e-3),
    drives_high=Drive(0.2 * 3.3, 1e-3),
    survives_volts=_CHIP_SURVIVES,
    absorbs_amps=_CHIP_ABSORBS_AMPS,
)
# The sheet of the FT6336U promises its levels only at 0.1 mA (table 3-2), less than the module
# itself takes from its touch bus. Assumed: the chip pulls the bus low as the I2C standard asks,
# 0.4 V at 3 mA (UM10204, table 10), and its interrupt a third as strongly in both directions.
TOUCH_BUS_SINK = Drive(0.4, 3e-3)
TOUCH_INTERRUPT_SINK = Drive(0.4, 1e-3)
_TOUCH_INTERRUPT = Pin(
    drives_low=TOUCH_INTERRUPT_SINK,
    drives_high=Drive(0.4, 1e-3),
    survives_volts=_CHIP_SURVIVES,
    absorbs_amps=_CHIP_ABSORBS_AMPS,
)
# Q2 and Q3 of the module are BSS138 too, with a pull-up to 5 V before and one to 3.3 V behind.
# While the line is low they join both sides, and the chip reads what the header has. While it
# is high, the pull-up on the chip's own side lifts it. The ratings are those of the drain.
TOUCH_BUS_LEVELS = Reads(Level(of_supply=0.3), Level(of_supply=0.7))
_TOUCH_BUS = Pin(
    reads=TOUCH_BUS_LEVELS,
    drives_low=TOUCH_BUS_SINK,
    pulls=(
        Pull(_PULL_UP_OHMS, _PULL_UP_OHMS, rail=_SCREEN_5V),
        Pull(_PULL_UP_OHMS, None),
    ),
    survives_volts=Level(50.0),
)

SCREEN = Chip(
    SCREEN_SUPPLY,
    {
        "3": _BUFFER_INPUT,  # Chip select.
        "4": _BUFFER_INPUT,  # Reset of the panel.
        "5": _BUFFER_INPUT,  # Data or command.
        "6": _BUFFER_INPUT,  # Data to the panel.
        "7": _BUFFER_INPUT,  # Clock.
        "8": _BACKLIGHT,
        "9": _PANEL_ANSWER,
        "10": _TOUCH_BUS,  # Clock. The controller may hold it low to gain time.
        "11": _BUFFER_INPUT,  # Reset of the touch controller.
        "12": _TOUCH_BUS,
        "13": _TOUCH_INTERRUPT,
    },
)

# Any adapter that `docs/host.md` allows. No model is approved. Assumed: it is no weaker than
# the two most common chips. Outputs: FT232R 1.04, table 8. Inputs: CP2102 rev. 1.2, page 5.
ADAPTER_SUPPLY = "adapter"
SERIAL_ADAPTER = Chip(
    ADAPTER_SUPPLY,
    {
        "2": Pin(reads=Reads(Level(0.8), Level(2.0)), leakage_amps=10e-6),
        "3": Pin(drives_low=Drive(0.5, 2e-3), drives_high=Drive(1.1, 1e-3)),
    },
)
