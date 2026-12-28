"""The LED load and its switch, TI TPS2553 in SOT-23-6 (SLVS841G, revised October 2026)."""

from __future__ import annotations

import math

from shared.dimensions import BOARD_SQUARES
from shared.electronics.sk9822 import (
    BRIGHTNESS_LEVELS,
    CHANNEL_AMPS_MAX,
    FRAME_COLOUR_ORDER,
    STATIC_AMPS,
)

from .spread import Spread

# Section 6.5: on-resistance at 25 C, and at most up to 125 C.
ON_RESISTANCE_OHMS_TYPICAL = 0.085
ON_RESISTANCE_OHMS_MAX = 0.135
ENABLE_OFF_VOLTS_MAX = 0.66
ENABLE_ON_VOLTS_MIN = 1.1
ENABLE_LEAKAGE_AMPS = 0.5e-6
# From the enable pin to a full output, into a small load (ton).
TURN_ON_SECONDS_MAX = 3e-3
# FAULT follows an overload, and the end of an overload, after this time.
FAULT_DELAY_SECONDS = Spread(3e-3, 7.5e-3, 11e-3)
# Section 6.3: the resistor range for which the limit equations hold.
LIMIT_RESISTOR_OHMS = (15e3, 232e3)

LED_COUNT = len(BOARD_SQUARES.led_chain)


def led_frame_amps(brightness: int) -> float:
    """Current of all LEDs showing full white at one of the 31 brightness steps."""
    steps = BRIGHTNESS_LEVELS - 1
    if not 0 <= brightness <= steps:
        raise ValueError(f"brightness must be 0 to {steps}")
    channels = len(FRAME_COLOUR_ORDER) * CHANNEL_AMPS_MAX * brightness / steps
    return LED_COUNT * (channels + STATIC_AMPS)


def led_limit_amps(limit_resistor: Spread) -> Spread:
    """The current limit that the resistor on ILIM sets: equations 1 to 3.

    The maker gives one curve for each limit, with the resistor in kohm and the current
    in mA. Each curve gets the end of the resistor's tolerance that makes it worse.
    """
    low, high = LIMIT_RESISTOR_OHMS
    if not low <= limit_resistor.minimum <= limit_resistor.maximum <= high:
        raise ValueError("the limit equations do not hold for this resistor")
    return Spread(
        25.230 / math.pow(limit_resistor.maximum / 1000, 1.016),
        23.950 / math.pow(limit_resistor.typical / 1000, 0.977),
        22.980 / math.pow(limit_resistor.minimum / 1000, 0.94),
    )
