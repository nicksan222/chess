"""A model of the board while it runs, for faults that last from microseconds to a millisecond.

    supply -- cable -- VBUS -- eFuse -- +5V --+-- Pi
                                         |    |
                                        C1    +-- LED switch -- LED_5V

Both switches are ideal ones, with the on-resistance, the limits and the reaction times of
their data sheets. The model does not know:

- The inductance of the board's copper. Real currents rise more slowly.
- The Pi's own input capacitors, which Raspberry Pi does not publish. They hold +5V longer.
- The regulation of the supply. Here it is a fixed voltage behind the cable.
- The warming of the switches. They may switch off sooner than in the model.
"""

from __future__ import annotations

from dataclasses import dataclass

from .efuse import ON_RESISTANCE_OHMS_TYPICAL as EFUSE_OHMS
from .led_supply import ON_RESISTANCE_OHMS_TYPICAL as LED_SWITCH_OHMS
from .usb_input import InputCorner
from .usb_inrush import CABLE_HENRY

# TPS259470A, SLVSFC9C, typical values, as the sheet has no others: the delay of the
# over-voltage trip (tOVLO, 6.6), and the reaction to a short. Above 2.01 times its limit
# (ISC, 6.5) the eFuse opens after 500 ns (tFT, 6.6). It comes back after 30 us and then holds
# the current at the limit (7.3.5.4).
OVERVOLTAGE_DELAY_SECONDS = 1.2e-6
SHORT_LIMIT_RATIO = 2.01
SHORT_DELAY_SECONDS = 0.5e-6
SHORT_PAUSE_SECONDS = 30e-6
# TPS2553, SLVS841G 6.5, typical: the time until the switch holds a short at its limit (tIOS).
LED_LIMIT_DELAY_SECONDS = 2e-6
# A switch that has noticed an overload keeps to its limit until the simulation ends: the
# current never falls below this level.
NEVER = -1.0


@dataclass(frozen=True)
class BulkCapacitor:
    """An electrolytic capacitor and the resistance in series with it."""

    farads: float
    ohms: float

    def rows(self, node: str) -> list[str]:
        """The capacitor from ``node`` to ground."""
        return [
            f"Rbulk_{node} {node} bulk_{node} {self.ohms}",
            f"Cbulk_{node} bulk_{node} 0 {self.farads}",
        ]


@dataclass(frozen=True)
class LedSupply:
    """The LED switch, switched on, and what lies behind it."""

    limit_amps: float
    bulk: BulkCapacitor
    led_amps: float

    def rows(self) -> list[str]:
        """The switch between ``five`` and ``led``, and the load on ``led``."""
        # `wanted` is what the on-resistance alone would let through, in limits.
        limit_volts = LED_SWITCH_OHMS * self.limit_amps
        passed = "(v(led_limited) < 0.5 ? v(wanted) : min(1, v(wanted)))"
        return [
            f"Bwanted wanted 0 V=max(0, v(five)-v(led))/{limit_volts}",
            *_threshold("wanted", "led_short", 1.0, NEVER),
            *_delayed("led_short", "led_limited", LED_LIMIT_DELAY_SECONDS),
            f"Bswitch five led I={self.limit_amps}*{passed}",
            *self.bulk.rows("led"),
            f"Bleds led 0 I={self.led_amps}*min(1, max(0, v(led)))",
        ]


@dataclass(frozen=True)
class RunningBoard:
    """One corner of the parts, and the loads at the moment of the fault."""

    usb: InputCorner
    supply_ohms: float
    efuse_limit_amps: float
    five_volt_bulk: BulkCapacitor
    five_volt_ceramic_farads: float
    header_amps: float
    # Without it the LEDs are switched off.
    leds: LedSupply | None
    cable_henry: float = CABLE_HENRY

    def rows(self, supply: str) -> list[str]:
        """The board on a supply, given as the value of an ngspice voltage source."""
        return [
            f"Vsupply supply 0 {supply}",
            f"Rsupply supply wire {self.supply_ohms}",
            f"Lsupply wire vbus {self.cable_henry}",
            *self.usb.rows(),
            # The nodes that say what a switch has noticed are at 0 or 1 V.
            "Vone one 0 1",
            *self._efuse(),
            *self.five_volt_bulk.rows("five"),
            f"Cceramic five 0 {self.five_volt_ceramic_farads}",
            f"Bheader five 0 I={self.header_amps}*min(1, max(0, v(five)))",
            # Next to nothing. Without it ngspice does not always find the voltages at the start.
            "Rleakage five 0 1meg",
            *(self.leds.rows() if self.leds else []),
            ".options method=gear",
        ]

    def _efuse(self) -> list[str]:
        # `demand` is what the on-resistance alone would let through, in limits.
        limit_volts = EFUSE_OHMS * self.efuse_limit_amps
        after_short = "(v(returned) < 0.5 ? 0 : min(1, v(demand)))"
        unlocked = f"(v(opened) < 0.5 ? v(demand) : {after_short})"
        usb = self.usb
        return [
            *_threshold("ovlo", "overvoltage", usb.trip_volts, usb.restart_volts),
            *_delayed("overvoltage", "locked", OVERVOLTAGE_DELAY_SECONDS),
            f"Bdemand demand 0 V=max(0, v(vbus)-v(five))/{limit_volts}",
            *_threshold("demand", "short", SHORT_LIMIT_RATIO, NEVER),
            *_delayed("short", "opened", SHORT_DELAY_SECONDS),
            *_delayed("opened", "returned", SHORT_PAUSE_SECONDS),
            f"Befuse vbus five I=v(locked) > 0.5 ? 0 : {self.efuse_limit_amps}*{unlocked}",
        ]


def _threshold(source: str, noticed: str, on: float, off: float) -> list[str]:
    """``noticed`` goes high when ``source`` rises above ``on``, and low again at ``off``."""
    middle, half = (on + off) / 2, (on - off) / 2
    return [
        f"S{noticed} one {noticed} {source} 0 {noticed}_model OFF",
        f"R{noticed} {noticed} 0 1k",
        f".model {noticed}_model sw(vt={middle} vh={half} ron=1 roff=1g)",
    ]


def _delayed(source: str, target: str, seconds: float) -> list[str]:
    """``target`` repeats ``source`` after a while."""
    return [
        f"B{target} {target}_line 0 V=v({source})",
        f"T{target} {target}_line 0 {target} 0 z0=1k td={seconds}",
        f"R{target}_end {target} 0 1k",
    ]
