"""What the power circuit can no longer do after one of its parts has failed.

The rules look at steady voltages, worked out with typical parts. An open capacitor changes
none of them, so of the capacitors only two have a rule: those for the slow start and for the
damping of the plug.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from enum import StrEnum

from pcb.board.nets import BoardNet
from pcb.harness import Net
from shared.components.power_supply import POWER_SUPPLY_OUTPUT_VOLTS

from .efuse import (
    FALLING_THRESHOLD_VOLTS,
    PIN_VOLTS_ABSOLUTE_MAX,
    RISING_THRESHOLD_VOLTS,
)
from .led_supply import ENABLE_OFF_VOLTS_MAX, ENABLE_ON_VOLTS_MIN, LIMIT_RESISTOR_OHMS
from .node_voltages import SHORT_OHMS, Link, node_volts
from .wrong_supply import WRONG_SUPPLY_VOLTS

# Just outside the trip window and the switch-off window of `docs/power.md`.
TOO_HIGH_VOLTS = 5.7
TOO_LOW_VOLTS = 3.8
# TI SLVSFC9C, section 6.3: the range of the resistor on ILM. Open, it leaves next to no
# current; shorted, the eFuse shuts down (section 7.3.5.3).
EFUSE_LIMIT_OHMS = (549.0, 6650.0)
# TI SLVS841G, section 6.5: FAULT pulls down to 180 mV at 1 mA.
FAULT_OUTPUT_OHMS = 180.0
# Raspberry Pi documentation, GPIO of the BCM2711. The older chips are less strict.
PI_LOW_VOLTS_MAX = 0.8
PI_HIGH_VOLTS_MIN = 2.0
PI_SUPPLY_VOLTS = 3.3
# Same page: the weakest pull-up inside the Pi, which the firmware switches on.
PI_PULL_UP = Link(BoardNet.THREE_VOLTS_THREE, BoardNet.LED_FAULT_N, 73e3)
# ST AN5225 revision 7, tables 5 and 7: how a supply for 3 A looks for a device.
SUPPLY_PULL_UP_OHMS = 10e3
DEVICE_VOLTS = (0.25, 2.04)

CLOSED_ROCKER = Link(BoardNet.ROCKER_SUPPLY, BoardNet.ROCKER_ON, SHORT_OHMS)


@dataclass(frozen=True)
class PowerCircuit:
    """The resistors and capacitors by reference; a capacitor has infinite resistance."""

    parts: Mapping[str, Link]

    def with_open(self, reference: str) -> PowerCircuit:
        return PowerCircuit(
            {name: part for name, part in self.parts.items() if name != reference}
        )

    def with_short(self, reference: str) -> PowerCircuit:
        failed = replace(self.parts[reference], ohms=SHORT_OHMS)
        return PowerCircuit({**self.parts, reference: failed})

    def answers_the_supply(self) -> bool:
        """A USB-C supply finds the board, whichever way round its plug is."""
        lowest, highest = DEVICE_VOLTS
        return all(
            lowest <= self._contact_volts(contact) <= highest
            for contact in (BoardNet.USB_CC1, BoardNet.USB_CC2)
        )

    def starts(self) -> bool:
        lowest_ohms, highest_ohms = EFUSE_LIMIT_OHMS
        # The output of the eFuse follows its slow-start pin.
        needed = BoardNet.VBUS, BoardNet.FIVE_VOLTS, BoardNet.EFUSE_DVDT
        # A shorted input capacitor leaves 1 ohm between the supply and ground.
        damping_volts = self._volts_at(
            BoardNet.INPUT_DAMPING, {BoardNet.VBUS: POWER_SUPPLY_OUTPUT_VOLTS}
        )
        return (
            not any(self._is_shorted(net) for net in needed)
            and not damping_volts > 0
            and lowest_ohms <= self._ohms_to_ground(BoardNet.EFUSE_ILM) <= highest_ohms
            and self._enable_volts(POWER_SUPPLY_OUTPUT_VOLTS)
            >= RISING_THRESHOLD_VOLTS.maximum
            and self._overvoltage_volts(POWER_SUPPLY_OUTPUT_VOLTS)
            < RISING_THRESHOLD_VOLTS.minimum
        )

    def lights_the_leds(self) -> bool:
        _, highest_ohms = LIMIT_RESISTOR_OHMS
        asked: dict[Net, float] = {BoardNet.LED_EN: PI_SUPPLY_VOLTS}
        return (
            not self._is_shorted(BoardNet.LED_5V)
            and self._ohms_to_ground(BoardNet.LED_SWITCH_ILIM) <= highest_ohms
            and self._volts_at(BoardNet.LED_SWITCH_EN, asked) >= ENABLE_ON_VOLTS_MIN
        )

    def reports_no_fault_by_itself(self) -> bool:
        return self._fault_line_volts() >= PI_HIGH_VOLTS_MIN

    def trips_above_the_window(self) -> bool:
        return self._overvoltage_volts(TOO_HIGH_VOLTS) >= RISING_THRESHOLD_VOLTS.maximum

    def stops_below_the_window(self) -> bool:
        return self._enable_volts(TOO_LOW_VOLTS) <= FALLING_THRESHOLD_VOLTS.minimum

    def protects_the_enable_pin(self) -> bool:
        return self._enable_volts(WRONG_SUPPLY_VOLTS) <= PIN_VOLTS_ABSOLUTE_MAX

    def starts_slowly(self) -> bool:
        return self._has_part_between(BoardNet.EFUSE_DVDT, BoardNet.GROUND)

    def damps_the_plug(self) -> bool:
        ohms = self._ohms_to_ground(BoardNet.INPUT_DAMPING)
        return SHORT_OHMS < ohms < math.inf and self._has_part_between(
            BoardNet.VBUS, BoardNet.INPUT_DAMPING
        )

    def keeps_the_leds_off_at_boot(self) -> bool:
        return self._volts_at(BoardNet.LED_SWITCH_EN, {}) <= ENABLE_OFF_VOLTS_MAX

    def limits_the_led_current(self) -> bool:
        lowest_ohms, _ = LIMIT_RESISTOR_OHMS
        return self._ohms_to_ground(BoardNet.LED_SWITCH_ILIM) >= lowest_ohms

    def reports_an_led_fault(self) -> bool:
        output = Link(BoardNet.LED_FAULT_N, BoardNet.GROUND, FAULT_OUTPUT_OHMS)
        return self._fault_line_volts(output) <= PI_LOW_VOLTS_MAX

    def _contact_volts(self, contact: Net) -> float:
        pull_up = Link(BoardNet.VBUS, contact, SUPPLY_PULL_UP_OHMS)
        return self._volts_at(contact, {BoardNet.VBUS: 5.0}, pull_up)

    def _enable_volts(self, supply_volts: float) -> float:
        supply: dict[Net, float] = {BoardNet.VBUS: supply_volts}
        return self._volts_at(BoardNet.EFUSE_EN, supply, CLOSED_ROCKER)

    def _overvoltage_volts(self, supply_volts: float) -> float:
        return self._volts_at(BoardNet.EFUSE_OVLO, {BoardNet.VBUS: supply_volts})

    def _fault_line_volts(self, *added: Link) -> float:
        supply: dict[Net, float] = {BoardNet.THREE_VOLTS_THREE: PI_SUPPLY_VOLTS}
        return self._volts_at(BoardNet.LED_FAULT_N, supply, PI_PULL_UP, *added)

    def _volts_at(self, net: Net, sources: Mapping[Net, float], *added: Link) -> float:
        """Not a number for a floating net, so that no rule about it holds."""
        links = [*self.parts.values(), *added]
        conducting = [link for link in links if math.isfinite(link.ohms)]
        volts = node_volts(conducting, {BoardNet.GROUND: 0.0, **sources})
        return volts.get(net, math.nan)

    def _has_part_between(self, first: Net, second: Net) -> bool:
        ends = {first, second}
        return any({part.first, part.second} == ends for part in self.parts.values())

    def _is_shorted(self, net: Net) -> bool:
        return self._ohms_to_ground(net) <= SHORT_OHMS

    def _ohms_to_ground(self, net: Net) -> float:
        """The resistance of the parts that lie directly between a net and ground."""
        ends = {net, BoardNet.GROUND}
        siemens = sum(
            1 / part.ohms
            for part in self.parts.values()
            if {part.first, part.second} == ends
        )
        return 1 / siemens if siemens else math.inf


type Duties = Mapping[str, Callable[[PowerCircuit], bool]]

# Whoever switches the board on misses one of these at once.
SEEN: Duties = {
    "a USB-C supply finds the board": PowerCircuit.answers_the_supply,
    "the eFuse starts the board": PowerCircuit.starts,
    "the Pi can light the LEDs": PowerCircuit.lights_the_leds,
    "the LED switch reports no fault by itself": PowerCircuit.reports_no_fault_by_itself,
}
# Nobody misses one of these until something else goes wrong as well.
UNSEEN: Duties = {
    "trips when the supply is too high": PowerCircuit.trips_above_the_window,
    "switches off when the supply is too low": PowerCircuit.stops_below_the_window,
    "the enable pin survives 20 V": PowerCircuit.protects_the_enable_pin,
    "+5V rises slowly": PowerCircuit.starts_slowly,
    "a wrong supply hardly rings when it is plugged in": PowerCircuit.damps_the_plug,
    "the LEDs are off while the Pi boots": PowerCircuit.keeps_the_leds_off_at_boot,
    "the LED switch limits its current": PowerCircuit.limits_the_led_current,
    "the LED switch reports a fault": PowerCircuit.reports_an_led_fault,
}


class Outcome(StrEnum):
    """What a failed part means for the person who uses the board."""

    DEAD = "the board or its LEDs do not work"
    HARMLESS = "the board works and keeps every protection"
    SILENT = "the board works, and nobody sees that a protection is gone"


def lost(duties: Duties, circuit: PowerCircuit) -> list[str]:
    """The duties that a circuit does not fulfil."""
    return [name for name, fulfilled in duties.items() if not fulfilled(circuit)]


def outcome_of(circuit: PowerCircuit) -> Outcome:
    if lost(SEEN, circuit):
        return Outcome.DEAD
    return Outcome.SILENT if lost(UNSEEN, circuit) else Outcome.HARMLESS
