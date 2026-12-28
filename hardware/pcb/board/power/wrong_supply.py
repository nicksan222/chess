"""A live supply that is too high reaches the plug while the rocker is on.

The over-voltage pin and the enable pin of the eFuse then start to rise together, each
behind its own resistors and its own capacitor. The board stays off only if the
over-voltage pin crosses its threshold first.
"""

from __future__ import annotations

import math

from .efuse import PIN_LEAKAGE_AMPS, RISING_THRESHOLD_VOLTS
from .rocker import RockerNetwork
from .spread import Spread, worst_case
from .usb_input import UsbInput

# The highest fixed voltage that a USB-C supply can put on the plug by mistake.
WRONG_SUPPLY_VOLTS = 20.0


def overvoltage_seconds(usb: UsbInput, supply_volts: float) -> Spread:
    """From the plug to the over-voltage lock of the eFuse.

    It raises a ValueError for a supply that some boards would let through.
    """

    def seconds(threshold: float, leakage: float, *parts: float) -> float:
        top, bottom, farads = parts
        source_ohms = _parallel(top, bottom)
        settled = source_ohms * (supply_volts / top - leakage)
        return _rise_seconds(threshold, settled, source_ohms * farads)

    return worst_case(
        seconds,
        RISING_THRESHOLD_VOLTS,
        PIN_LEAKAGE_AMPS,
        usb.overvoltage_top,
        usb.overvoltage_bottom,
        usb.overvoltage_filter,
    )


def enable_seconds(network: RockerNetwork, supply_volts: float) -> Spread:
    """From the plug to the enabling of the eFuse, with the rocker on."""

    def seconds(threshold: float, leakage: float, *parts: float) -> float:
        series, load, top, bottom, farads = parts
        above_pin = _parallel(series, load) + top
        source_ohms = _parallel(above_pin, bottom)
        contact_volts = supply_volts * load / (series + load)
        settled = source_ohms * (contact_volts / above_pin - leakage)
        return _rise_seconds(threshold, settled, source_ohms * farads)

    return worst_case(
        seconds,
        RISING_THRESHOLD_VOLTS,
        PIN_LEAKAGE_AMPS,
        network.series,
        network.load,
        network.top,
        network.bottom,
        network.filter_capacitor,
    )


def _parallel(first: float, second: float) -> float:
    return first * second / (first + second)


def _rise_seconds(threshold: float, settled: float, time_constant: float) -> float:
    """The time in which a charging capacitor reaches a threshold, if ever."""
    if settled <= threshold:
        return math.inf
    return -time_constant * math.log(1 - threshold / settled)
