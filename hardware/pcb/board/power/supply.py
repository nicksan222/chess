"""Voltages along the supply path, from the USB-C plug to the Pi and to the last LED.

    plug -- cable -- socket -- eFuse -- shared --+-- +5V plane -- header -- Pi
                                                 |
                                                 +-- LED switch -- LED_5V plane -- LED

Each resistance is at its upper limit and includes the way back through ground, so the
results are the low end of what to expect. The copper is the exception: it has its nominal
thickness. `docs/pcb-assumptions.md` says what that and the smallest currents, which are left
out, can take. Values marked "assumed" have no drawing or sheet behind them: a measurement on
the first board has to confirm them.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from shared.components.power_supply import POWER_SUPPLY_OUTPUT_VOLTS

from .efuse import ON_RESISTANCE_OHMS_MAX as EFUSE_OHMS
from .efuse import ON_RESISTANCE_OHMS_TYPICAL as COOL_EFUSE_OHMS
from .led_supply import ON_RESISTANCE_OHMS_MAX as LED_SWITCH_OHMS
from .led_supply import ON_RESISTANCE_OHMS_TYPICAL as COOL_LED_SWITCH_OHMS
from .led_supply import led_frame_amps
from .spread import Spread

# USB-C: 50 mohm per contact at the end of its life (USB Type-C R2.0, 3.7.8.1). Four
# contacts carry the supply and four carry ground.
USB_CONTACT_OHMS = 0.050 / 4
SOCKET_OHMS = 2 * USB_CONTACT_OHMS

# The board's own copper at 60 C, calculated from the routed KiCad board and rounded up.
# Every generation compares the board with these values again (`copper_checks.py`).
#
# From the socket over the surge clamp to the eFuse.
INPUT_COPPER_OHMS = 0.0036
# From the eFuse round the openings to the header, and through both ground planes back.
FIVE_VOLT_PLANE_OHMS = 0.0120
GROUND_PLANE_OHMS = 0.0044
# Header: 20 mohm per contact, two for the supply and eight for ground (assumed, from the
# drawing of a similar header, Adafruit 1992).
HEADER_OHMS = 0.020 / 2 + 0.020 / 8
PI_BRANCH_OHMS = FIVE_VOLT_PLANE_OHMS + GROUND_PLANE_OHMS + HEADER_OHMS
# From the eFuse to the LED switch, on to the farthest LED, and through ground back, with
# the current spread over all LEDs.
LED_COPPER_OHMS = 0.0140
LED_BRANCH_OHMS = LED_COPPER_OHMS + LED_SWITCH_OHMS
# The part of both ways that the Pi and the LEDs share, in +5V behind the eFuse and in
# ground. Each loses here what the other draws, on top of its own current.
SHARED_COPPER_OHMS = 0.0062

# Loads on +3V3, which the Pi's regulator takes from its header pins. Both are estimates.
DISPLAY_AMPS = 0.10
SENSOR_AMPS = 0.05

# The Pi reports a low supply here. Its detector may be off by 5 % in either direction
# (Raspberry Pi documentation, power supplies), and the Zero 2 W has none.
PI_WARNING_VOLTS = 4.63
PI_WARNING_TOLERANCE = 0.05


def _cable_ohms(length_m: float, ohms_per_metre: float) -> float:
    """Both wires at about 40 C, where copper has 1.08 times its resistance at 20 C.

    To a whole milliohm: the real length and temperature are not known any better.
    """
    return round(2 * length_m * ohms_per_metre * 1.08, 3)


# Product briefs: 1.5 m of 18 AWG on the 15 W supply, 1.2 m of 17 AWG on the 27 W supply.
CABLE_15W_OHMS = _cable_ohms(1.5, 0.02095)
CABLE_27W_OHMS = _cable_ohms(1.2, 0.01661)

# Ripple and noise from the lowest to the highest point (15 W product brief). The brief gives
# no frequency, so the ripple is taken to be slow enough for no capacitor to hold it back. The
# brief of the 27 W supply has no figure; the same one is assumed.
RIPPLE_VOLTS = 0.120


@dataclass(frozen=True)
class SupplyCase:
    """One assumption about the supply: its voltage, and what the cable takes off it."""

    volts: float
    cable_ohms: float = 0.0

    @property
    def ohms_to_five_volts(self) -> float:
        """From the supply through the eFuse, and back through ground."""
        return self.cable_ohms + SOCKET_OHMS + INPUT_COPPER_OHMS + EFUSE_OHMS

    @property
    def ripple_trough(self) -> SupplyCase:
        """The same supply at the lowest point of its ripple."""
        return replace(self, volts=self.volts - RIPPLE_VOLTS / 2)

    @property
    def ripple_crest(self) -> SupplyCase:
        """The same supply at the highest point of its ripple."""
        return replace(self, volts=self.volts + RIPPLE_VOLTS / 2)


# Load regulation is 5 % and line regulation 2 % (15 W product brief). The brief does not
# say whether the voltage is that of the plug, so the cable counts on top in most cases.
NOMINAL = SupplyCase(POWER_SUPPLY_OUTPUT_VOLTS, CABLE_15W_OHMS)
LOW_AT_PLUG = SupplyCase(POWER_SUPPLY_OUTPUT_VOLTS * 0.95)
LOW_BEHIND_CABLE = SupplyCase(POWER_SUPPLY_OUTPUT_VOLTS * 0.95, CABLE_15W_OHMS)
LOWEST_BEHIND_CABLE = SupplyCase(POWER_SUPPLY_OUTPUT_VOLTS * 0.93, CABLE_15W_OHMS)
LOWEST_27W = SupplyCase(POWER_SUPPLY_OUTPUT_VOLTS * 0.93, CABLE_27W_OHMS)
LOW_CASES = (NOMINAL, LOW_AT_PLUG, LOW_BEHIND_CABLE, LOWEST_BEHIND_CABLE, LOWEST_27W)
HIGH_AT_PLUG = SupplyCase(POWER_SUPPLY_OUTPUT_VOLTS * 1.05)
HIGHEST_AT_PLUG = SupplyCase(POWER_SUPPLY_OUTPUT_VOLTS * 1.07)

# Currents of a bare Pi. Raspberry Pi documentation, power supplies: typical current of the
# 3B, idle and at work, and the largest under a stress test. The first is the limit that the
# firmware's processor setting has to hold.
PI_LIMITED_AMPS = 0.75
PI_3B_IDLE_AMPS = 0.30
PI_3B_TYPICAL_AMPS = 0.40
PI_3B_PEAK_AMPS = 1.34
PI_4B_PEAK_AMPS = 1.25


@dataclass(frozen=True)
class RailVoltages:
    """What arrives at each stage of the path for one supply and one load."""

    socket: float
    pi: float
    farthest_led: float


def rail_voltages(case: SupplyCase, pi_amps: float, led_amps: float) -> RailVoltages:
    """Follow the current from the supply to both ends of the path."""
    header_amps = pi_amps + DISPLAY_AMPS + SENSOR_AMPS
    total = header_amps + led_amps
    socket = case.volts - total * (case.cable_ohms + SOCKET_OHMS)
    five_volts = case.volts - total * case.ohms_to_five_volts
    return RailVoltages(
        socket=socket,
        pi=five_volts - header_amps * PI_BRANCH_OHMS - led_amps * SHARED_COPPER_OHMS,
        farthest_led=five_volts
        - led_amps * LED_BRANCH_OHMS
        - header_amps * SHARED_COPPER_OHMS,
    )


def dark_led_volts(case: SupplyCase) -> float:
    """The most that dark LEDs see: no loss in the contacts, both switches cool, the Pi idle."""
    led_amps = led_frame_amps(0)
    total = PI_3B_IDLE_AMPS + DISPLAY_AMPS + SENSOR_AMPS + led_amps
    five_volts = case.volts - total * (
        case.cable_ohms + INPUT_COPPER_OHMS + COOL_EFUSE_OHMS
    )
    return five_volts - led_amps * COOL_LED_SWITCH_OHMS


def amps_with_shorted_leds(pi_amps: float, led_limit: Spread) -> float:
    """The most the board draws while the LED switch holds a short at its limit."""
    return pi_amps + DISPLAY_AMPS + SENSOR_AMPS + led_limit.maximum
