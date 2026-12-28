"""What else plugs into the board: the screen module and a serial adapter.

Their pins are described as in `chips`, numbered as on the board's connector. What none of
their documents states is an estimate and says so.
"""

from dataclasses import replace

from .pins import Chip, Drive, Level, Pin, Pull, Reads, within

# Waveshare 29318, schematic of the 3.5 inch capacitive touch module. A TXS0108E (TI SCES642L)
# stands between the cable and both controllers: ratings 5.1, levels 5.3 and 5.5. Its pull-ups
# (7.3.5) are 4 kohm, and 40 kohm while the line is low, without a tolerance: 50 % is assumed.
_TRANSLATOR_PULL_UP = Pull(while_low=within(40e3, 0.5), while_high=within(4e3, 0.5))
_TO_SCREEN = Pin(
    reads=Reads(Level(0.15), Level(-0.4, of_supply=1)),
    pulls=(_TRANSLATOR_PULL_UP,),
    leakage_amps=2e-6,
    survives_volts=Level(6.5),
)
# Behind the translator the module pulls the chip select down with 10 kohm.
_SELECT_PULL_DOWN = Pull(within(10e3, 0.05), within(10e3, 0.05), up=False)
_SCREEN_SELECT = replace(_TO_SCREEN, pulls=(_TRANSLATOR_PULL_UP, _SELECT_PULL_DOWN))
# Towards the Pi the translator pulls low by itself, and high with its pull-up.
_TOUCH_BUS = replace(_TO_SCREEN, drives_low=Drive(0.55, 400e-6))
_FROM_SCREEN = replace(_TOUCH_BUS, reads=None)
# Both resets pass a transistor that conducts while the line is low, so the pull-ups on its two
# sides, 4.7 kohm each, then act together. The controllers read 0.3 and 0.7 of their supply:
# ST7796S page 48, and the FT6x36 family sheet, table 3-2. 5 % for the resistors is assumed.
_SCREEN_RESET = Pin(
    reads=Reads(Level(of_supply=0.3), Level(of_supply=0.7)),
    pulls=(Pull(while_low=within(4.7e3 / 2, 0.05), while_high=within(4.7e3, 0.05)),),
)
# 1 kohm into the base of a transistor. Assumed: dark up to 0.4 V, where a silicon transistor
# does not conduct yet, so that the line gets no help to stay low; and fully lit from 2 V,
# which gives it more than 1 mA. While it is lit, the resistor counts as if it ended at ground.
BACKLIGHT_LEVELS = Reads(Level(0.4), Level(2.0))
_BACKLIGHT = Pin(
    reads=BACKLIGHT_LEVELS,
    pulls=(Pull(while_low=None, while_high=within(1e3, 0.05), up=False),),
)

SCREEN = Chip(
    "1",
    {
        "2": _BACKLIGHT,
        "4": _TO_SCREEN,  # Clock.
        "5": _TO_SCREEN,  # Data to the panel.
        "6": _FROM_SCREEN,  # Data from the panel.
        "7": _TO_SCREEN,  # Data or command.
        "8": _SCREEN_RESET,
        "9": _SCREEN_SELECT,
        "12": _SCREEN_RESET,
        "13": _TOUCH_BUS,  # Clock. The controller may hold it low to gain time.
        "14": _TOUCH_BUS,
        "15": _FROM_SCREEN,  # Touch interrupt.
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
