"""A model of the board while it runs, starts or rests between two tries.

    supply -- cable -- VBUS -- input switch -- +5V --+-- Pi
                                                |    |
                                               C1    +-- LED switch -- LED_5V

`switch_model.py` describes the input switch. The LED switch is an ideal one, with the
on-resistance, the limit and the reaction time of its data sheet. The model does not know:

- The inductance of the board's copper. Real currents rise more slowly.
- The Pi's own input capacitors, which Raspberry Pi does not publish. They hold +5V longer.
- The warming of the LED switch. It may switch off sooner than in the model.
"""

from __future__ import annotations

from dataclasses import dataclass

from .led_supply import ON_RESISTANCE_OHMS_TYPICAL as LED_SWITCH_OHMS
from .switch_model import SwitchCorner
from .usb_input import InputCorner

# Assumed: 0.7 uH per metre of wire pair. The longest cable of an approved supply has 1.5 m.
CABLE_HENRY = 1e-6
APPROVED_CABLES_HENRY = (0.2e-6, 0.5e-6, CABLE_HENRY)
# About 7 cm, and about 3 m.
SHORT_CABLE_HENRY, LONG_CABLE_HENRY = 0.05e-6, 2e-6
CABLES_HENRY = (SHORT_CABLE_HENRY, *APPROVED_CABLES_HENRY, LONG_CABLE_HENRY)
# TPS2553, SLVS841G 6.5, typical: the time until the switch holds a short at its limit (tIOS).
LED_LIMIT_DELAY_SECONDS = 2e-6
# Assumed: below this voltage the regulators of a Pi draw nothing any more.
PI_STOPS_VOLTS = 3.0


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


# Assumed for the output of a supply that limits its current. No brief names either value, and
# `switch_heat_test.py` tries others.
SUPPLY_CAPACITOR = BulkCapacitor(1000e-6, 0.02)


@dataclass(frozen=True)
class Supply:
    """A supply behind its cable: a voltage, or a PWL source, and what limits its current."""

    volts: str
    ohms: float
    limit_amps: float | None = None
    henry: float = CABLE_HENRY
    # At its output. Only a supply with a limit has one: the voltage of the other never gives way.
    capacitor: BulkCapacitor = SUPPLY_CAPACITOR
    # Whether the node ``plugged`` closes and opens the contact of the plug.
    plug: bool = False

    def rows(self) -> list[str]:
        """From the supply to ``vbus``; ``i(lsupply)`` is what flows through the cable."""
        cable = [
            f"Rsupply supply wire {self.ohms}",
            f"Lsupply wire {'socket' if self.plug else 'vbus'} {self.henry}",
        ]
        if self.plug:
            cable += [
                "Splug socket vbus plugged 0 plug ON",
                ".model plug sw(vt=0.5 vh=0.2 ron=1m roff=1meg)",
            ]
        if self.limit_amps is None:
            return [f"Vsupply supply 0 {self.volts}", *cable]
        return [
            f"Vsupply set 0 {self.volts}",
            f"Bsupply 0 supply I=min({self.limit_amps}, max(0, (v(set)-v(supply))/0.01))",
            *self.capacitor.rows("supply"),
            *cable,
        ]


@dataclass(frozen=True)
class LedSupply:
    """The LED switch, switched on, and what lies behind it."""

    limit_amps: float
    bulk: BulkCapacitor
    led_amps: float

    def rows(self) -> list[str]:
        """The switch between ``five`` and ``led``, and the load on ``led``."""
        # `wanted` is what the on-resistance alone would let through, in limits. A switch that
        # has noticed an overload keeps to its limit until the simulation ends.
        limit_volts = LED_SWITCH_OHMS * self.limit_amps
        passed = "(v(led_limited) < 0.5 ? v(wanted) : min(1, v(wanted)))"
        return [
            f"Bwanted wanted 0 V=max(0, v(five)-v(led))/{limit_volts}",
            "Vone one 0 1",
            "Sled_short one led_short wanted 0 led_short_model OFF",
            "Rled_short led_short 0 1k",
            ".model led_short_model sw(vt=0 vh=1 ron=1 roff=1g)",
            "Bled_limited led_limited_line 0 V=v(led_short)",
            (
                "Tled_limited led_limited_line 0 led_limited 0 z0=1k"
                f" td={LED_LIMIT_DELAY_SECONDS}"
            ),
            "Rled_limited_end led_limited 0 1k",
            f"Bswitch five led I={self.limit_amps}*{passed}",
            *self.bulk.rows("led"),
            f"Bleds led 0 I={self.led_amps}*min(1, max(0, v(led)))",
        ]


@dataclass(frozen=True)
class RunningBoard:
    """One corner of the parts, and the loads at the moment of the fault."""

    supply: Supply
    usb: InputCorner
    switch: SwitchCorner
    five_volt_bulk: BulkCapacitor
    five_volt_ceramic_farads: float
    header_amps: float = 0.0
    # How much of this load is there, 1 for all of it.
    header_load: str = "DC 1"
    # Without it the LEDs are switched off.
    leds: LedSupply | None = None
    # How the rocker moves, 1 for closed.
    contact: str = "DC 1"

    def rows(self) -> list[str]:
        """The whole board as ngspice elements."""
        return [
            *self.supply.rows(),
            *self.usb.rows(),
            *self.switch.rows(self.contact),
            *self.five_volt_bulk.rows("five"),
            f"Cceramic five 0 {self.five_volt_ceramic_farads}",
            f"Vheader header_load 0 {self.header_load}",
            (
                f"Bheader five 0 I={self.header_amps}*v(header_load)"
                f"*min(1, max(0, (v(five)-{PI_STOPS_VOLTS})*2))"
            ),
            # Next to nothing. Without it ngspice does not always find the voltages at the start.
            "Rleakage five 0 1meg",
            *(self.leds.rows() if self.leds else []),
            # A picofarad at every node (cshunt) helps it over the sudden moves of the switch.
            (
                ".options method=gear reltol=3e-3 abstol=1e-8 vntol=1e-5 chgtol=1e-13 gmin=1e-11"
                " itl4=300 cshunt=1e-12"
            ),
        ]
