"""Settings of the input eFuse, TI TPS259470A (SLVSFC9C, revised May 2026).

The limits are the electrical characteristics of section 6.5, over -40 to 125 C.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .spread import Spread, worst_case

# The enable pin (VUVLO) and the over-voltage pin (VOV) have the same limits.
RISING_THRESHOLD_VOLTS = Spread(1.183, 1.20, 1.223)
FALLING_THRESHOLD_VOLTS = Spread(1.076, 1.09, 1.116)
# IENLKG and IOVLKG.
PIN_LEAKAGE_AMPS = Spread(-0.1e-6, 0.0, 0.1e-6)
# ILIM at the tabulated resistor nearest to ours. The limit is inversely proportional to
# the resistor (equation 5), so its spread carries over.
LIMIT_AT_REFERENCE_AMPS = Spread(1.800, 2.028, 2.200)
REFERENCE_LIMIT_OHMS = 1650.0
# RON at 25 C, and at most up to 125 C.
ON_RESISTANCE_OHMS_TYPICAL = 0.0282
ON_RESISTANCE_OHMS_MAX = 0.045
# IdVdt. Equation 4, slew [V/ms] = 2000 / C [pF], holds for its typical value.
SLEW_CURRENT_AMPS = Spread(0.81e-6, 2.21e-6, 3.82e-6)
SLEW_VOLT_FARADS_PER_SECOND = 2e-6
# VIN, recommended (section 6.3) and absolute (section 6.1), how fast it may rise and fall
# there, and the two threshold pins (section 6.1).
INPUT_VOLTS_MAX = 23.0
INPUT_VOLTS_ABSOLUTE_MAX = 28.0
INPUT_RISE_VOLTS_PER_US_MAX = 100.0
INPUT_FALL_VOLTS_PER_US_MAX = 10.0
PIN_VOLTS_ABSOLUTE_MAX = 6.5


@dataclass(frozen=True)
class SupplyThresholds:
    """The supply voltage at which a pin crosses its thresholds, going up and down."""

    rising: Spread
    falling: Spread


def supply_thresholds(
    supply_volts: Callable[..., float], *parts: Spread
) -> SupplyThresholds:
    """Refer both thresholds of a pin to the supply in front of its resistors.

    ``supply_volts`` takes the voltage and the leakage current of the pin, then the parts.
    """
    return SupplyThresholds(
        worst_case(supply_volts, RISING_THRESHOLD_VOLTS, PIN_LEAKAGE_AMPS, *parts),
        worst_case(supply_volts, FALLING_THRESHOLD_VOLTS, PIN_LEAKAGE_AMPS, *parts),
    )


def overvoltage_window(top: Spread, bottom: Spread) -> SupplyThresholds:
    """The input voltages at which the eFuse trips and at which it starts again."""

    def input_volts(pin: float, leakage: float, top: float, bottom: float) -> float:
        return pin + top * (pin / bottom + leakage)

    return supply_thresholds(input_volts, top, bottom)


def current_limit_amps(limit_resistor: Spread) -> Spread:
    """The overload limit that the resistor on ILM sets."""

    def limit(at_reference: float, ohms: float) -> float:
        return at_reference * REFERENCE_LIMIT_OHMS / ohms

    return worst_case(limit, LIMIT_AT_REFERENCE_AMPS, limit_resistor)


def output_slew(slew_capacitor: Spread) -> Spread:
    """Rise of the output in volts per second while the eFuse starts."""

    def slew(pin_amps: float, farads: float) -> float:
        share_of_typical = pin_amps / SLEW_CURRENT_AMPS.typical
        return share_of_typical * SLEW_VOLT_FARADS_PER_SECOND / farads

    return worst_case(slew, SLEW_CURRENT_AMPS, slew_capacitor)


def startup_amps(slew: Spread, load_farads: Spread) -> Spread:
    """Charging current of the rail. It does not hold after an over-voltage event.

    The eFuse then skips the slow start (section 7.3.3), so its current limit is all that
    holds the current.
    """

    def charging(volts_per_second: float, farads: float) -> float:
        return volts_per_second * farads

    return worst_case(charging, slew, load_farads)
