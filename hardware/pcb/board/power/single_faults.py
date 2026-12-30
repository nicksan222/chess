"""What the power circuit can no longer do after one of its parts has failed.

Most rules look at steady voltages, worked out with typical parts. An open capacitor changes
none of them, and a resistor beside it seldom does. What these do in time has a rule that asks
only for the part: `faults_in_time_test.py` simulates what happens without it.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from pcb.board.nets import BoardNet
from pcb.board.signals.levels.raspberry_pi import PI_PULL_UP_OHMS
from pcb.harness import Net
from shared.components.power_supply import POWER_SUPPLY_OUTPUT_VOLTS

from .led_supply import ENABLE_OFF_VOLTS_MAX, ENABLE_ON_VOLTS_MIN, LIMIT_RESISTOR_OHMS
from .node_voltages import SHORT_OHMS, Link, node_volts
from .switch_state import JUST_PLUGGED_IN, RUNNING, Diode, SwitchState, steady_switch

# Just outside the trip window and the switch-off window of `docs/power.md`.
TOO_HIGH_VOLTS = 5.75
TOO_LOW_VOLTS = 3.7
# TI SLVS841G, section 6.5: FAULT pulls down to 180 mV at 1 mA.
FAULT_OUTPUT_OHMS = 180.0
# Raspberry Pi documentation, GPIO of the BCM2711 and the RP1. The older chips are less strict.
PI_LOW_VOLTS_MAX = 0.8
PI_HIGH_VOLTS_MIN = 2.0
PI_SUPPLY_VOLTS = 3.3
# The weakest pull-up inside any Pi. The firmware switches it on.
PI_PULL_UP = Link(BoardNet.THREE_VOLTS_THREE, BoardNet.LED_FAULT_N, PI_PULL_UP_OHMS[1])
# ST AN5225 revision 7, tables 5 and 7: how a supply for 3 A looks for a device.
SUPPLY_PULL_UP_OHMS = 10e3
DEVICE_VOLTS = (0.25, 2.04)


@dataclass(frozen=True)
class PowerCircuit:
    """The two-ended parts by reference; a capacitor has infinite resistance."""

    parts: Mapping[str, Link | Diode]

    def with_open(self, reference: str) -> PowerCircuit:
        return PowerCircuit(
            {name: part for name, part in self.parts.items() if name != reference}
        )

    def with_short(self, reference: str) -> PowerCircuit:
        part = self.parts[reference]
        ends = (
            (part.anode, part.cathode)
            if isinstance(part, Diode)
            else (part.first, part.second)
        )
        return PowerCircuit({**self.parts, reference: Link(*ends, SHORT_OHMS)})

    def answers_the_supply(self) -> bool:
        """A USB-C supply finds the board, whichever way round its plug is."""
        lowest, highest = DEVICE_VOLTS
        return all(
            lowest <= self._contact_volts(contact) <= highest
            for contact in (BoardNet.USB_CC1, BoardNet.USB_CC2)
        )

    def starts(self) -> bool:
        # A shorted input capacitor leaves 1 ohm between the supply and ground.
        damping_volts = self._volts_at(
            BoardNet.INPUT_DAMPING, {BoardNet.VBUS: POWER_SUPPLY_OUTPUT_VOLTS}
        )
        return (
            not any(
                self._is_shorted(net) for net in (BoardNet.VBUS, BoardNet.FIVE_VOLTS)
            )
            and not damping_volts > 0
            and self._settles(POWER_SUPPLY_OUTPUT_VOLTS, JUST_PLUGGED_IN).closed
        )

    def obeys_the_rocker(self) -> bool:
        volts = POWER_SUPPLY_OUTPUT_VOLTS
        return not self._settles(volts, RUNNING, rocker_closed=False).closed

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
        return not self._settles(TOO_HIGH_VOLTS, RUNNING).closed

    def stops_below_the_window(self) -> bool:
        return not self._settles(TOO_LOW_VOLTS, RUNNING).closed

    def waits_after_a_trip(self) -> bool:
        """The output for a good supply goes low as well, and empties the wait capacitor."""
        return self._settles(TOO_HIGH_VOLTS, RUNNING).too_low

    def opens_fast(self) -> bool:
        """The comparator pulls at the base with some hundred microamperes, not with all."""
        drive = self._ohms_between(BoardNet.OVERVOLTAGE_N, BoardNet.SWITCH_BASE)
        return SHORT_OHMS < drive < math.inf

    def holds_the_gate_against_a_plug(self) -> bool:
        ramp = self._ohms_between(BoardNet.SWITCH_GATE, BoardNet.SWITCH_RAMP)
        return ramp > SHORT_OHMS

    def starts_slowly(self) -> bool:
        ramp = self._ohms_between(BoardNet.SWITCH_GATE, BoardNet.SWITCH_RAMP)
        return ramp < math.inf and self._has_part_between(
            BoardNet.SWITCH_RAMP, BoardNet.FIVE_VOLTS
        )

    def rests_between_two_tries(self) -> bool:
        """The wait capacitor is there, is emptied by each trip, and fills up slowly."""
        output, wait = BoardNet.SUPPLY_GOOD, BoardNet.SWITCH_WAIT
        return (
            self._has_part_between(wait, BoardNet.GROUND)
            and self._ohms_between(output, wait) < math.inf
            and self._has_part_between(output, BoardNet.LOW_SUPPLY_SENSE)
            and self._ohms_between(output, BoardNet.SWITCH_BASE) > SHORT_OHMS
        )

    def keeps_the_comparators_awake(self) -> bool:
        """While a short pulls VBUS down. The resistor spares the diode the rush of a plug."""
        feed, held = BoardNet.COMPARATOR_FEED, BoardNet.COMPARATOR_SUPPLY
        return (
            self._ohms_between(BoardNet.VBUS, feed) > SHORT_OHMS
            and any(
                isinstance(part, Diode) and (part.anode, part.cathode) == (feed, held)
                for part in self.parts.values()
            )
            and self._has_part_between(held, BoardNet.GROUND)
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

    def _settles(
        self, supply_volts: float, before: SwitchState, *, rocker_closed: bool = True
    ) -> SwitchState:
        diodes = [part for part in self.parts.values() if isinstance(part, Diode)]
        return steady_switch(
            self._links, diodes, supply_volts, rocker_closed=rocker_closed
        ).settle(before)

    def _fault_line_volts(self, *added: Link) -> float:
        supply: dict[Net, float] = {BoardNet.THREE_VOLTS_THREE: PI_SUPPLY_VOLTS}
        return self._volts_at(BoardNet.LED_FAULT_N, supply, PI_PULL_UP, *added)

    def _volts_at(self, net: Net, sources: Mapping[Net, float], *added: Link) -> float:
        """Not a number for a floating net, so that no rule about it holds."""
        links = [*self._links, *added]
        conducting = [link for link in links if math.isfinite(link.ohms)]
        volts = node_volts(conducting, {BoardNet.GROUND: 0.0, **sources})
        return volts.get(net, math.nan)

    @property
    def _links(self) -> list[Link]:
        return [part for part in self.parts.values() if isinstance(part, Link)]

    def _has_part_between(self, first: Net, second: Net) -> bool:
        return any({part.first, part.second} == {first, second} for part in self._links)

    def _is_shorted(self, net: Net) -> bool:
        return self._ohms_to_ground(net) <= SHORT_OHMS

    def _ohms_to_ground(self, net: Net) -> float:
        return self._ohms_between(net, BoardNet.GROUND)

    def _ohms_between(self, first: Net, second: Net) -> float:
        """The resistance of the parts that lie directly between two nets."""
        siemens = sum(
            1 / part.ohms
            for part in self._links
            if {part.first, part.second} == {first, second}
        )
        return 1 / siemens if siemens else math.inf


type Duties = Mapping[str, Callable[[PowerCircuit], bool]]

# Whoever switches the board on misses one of these at once.
SEEN: Duties = {
    "a USB-C supply finds the board": PowerCircuit.answers_the_supply,
    "the board starts": PowerCircuit.starts,
    "the rocker switches the board off": PowerCircuit.obeys_the_rocker,
    "the Pi can light the LEDs": PowerCircuit.lights_the_leds,
    "the LED switch reports no fault by itself": PowerCircuit.reports_no_fault_by_itself,
}
# Nobody misses one of these until something else goes wrong as well.
UNSEEN: Duties = {
    "trips when the supply is too high": PowerCircuit.trips_above_the_window,
    "switches off when the supply is too low": PowerCircuit.stops_below_the_window,
    "waits after a supply that was too high": PowerCircuit.waits_after_a_trip,
    "opens fast when the supply runs away": PowerCircuit.opens_fast,
    "stays off while 20 V are plugged in": PowerCircuit.holds_the_gate_against_a_plug,
    "+5V rises slowly": PowerCircuit.starts_slowly,
    "rests between two tries on a short": PowerCircuit.rests_between_two_tries,
    "still judges while a short pulls VBUS down": PowerCircuit.keeps_the_comparators_awake,
    "the LEDs are off while the Pi boots": PowerCircuit.keeps_the_leds_off_at_boot,
    "the LED switch limits its current": PowerCircuit.limits_the_led_current,
    "the LED switch reports a fault": PowerCircuit.reports_an_led_fault,
}


class Outcome(StrEnum):
    """What a failed part means for the person who uses the board."""

    DEAD = "the board or its LEDs do not work, or it cannot be switched off"
    HARMLESS = "the board works and keeps every protection"
    SILENT = "the board works, and nobody sees that a protection is gone"


def lost(duties: Duties, circuit: PowerCircuit) -> list[str]:
    """The duties that a circuit does not fulfil."""
    return [name for name, fulfilled in duties.items() if not fulfilled(circuit)]


def outcome_of(circuit: PowerCircuit) -> Outcome:
    if lost(SEEN, circuit):
        return Outcome.DEAD
    return Outcome.SILENT if lost(UNSEEN, circuit) else Outcome.HARMLESS
