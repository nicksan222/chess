"""The input switch in ngspice, part by part, at the corner that a question needs.

    VBUS --+------------- transistor ------------- +5V
           |                 | gate
           |   clamp (PNP) --+-- pull-down       overvoltage ---- "too high" --+
           |      | base     +-- ramp to +5V, hold to VBUS                     +-- base
           |      +----------------------------- low supply ----- "good" ------+
           |                                                        |
           +-- resistor, diode -- held supply of the chips          +-- wait capacitor

``vbus`` and ``five`` are the nodes at its ends. The model does not know:

- The warming of the transistor. A warm one conducts a little earlier.
- Its behaviour below the first ampere, where a real one conducts softly instead of not at all.
- The spread of the comparators' delay, for which the sheets give typical values only.
- The current that the reference needs. `reference_amps` in `input_switch.py` tells it.
- What a part does beyond its ratings. A real transistor breaks down.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from shared.electronics.references import ComponentReference as Ref

from .ceramic_bias import INPUT_4U7
from .contract import capacitance, resistance
from .input_switch import (
    BIAS_AMPS,
    LOWEST_THRESHOLD_VOLTS,
    OFFSET_VOLTS,
    REFERENCE_VOLTS,
)
from .spread import Spread

RESISTORS = (
    Ref.ROCKER_SERIES,
    Ref.ROCKER_LOAD,
    Ref.OVERVOLTAGE_TOP,
    Ref.OVERVOLTAGE_BOTTOM,
    Ref.LOW_SUPPLY_TOP,
    Ref.LOW_SUPPLY_BOTTOM,
    Ref.LOW_SUPPLY_OUTPUT_SHARE,
    Ref.COMPARATOR_FEED,
    Ref.REFERENCE_FEED,
    Ref.OVERVOLTAGE_DRIVE,
    Ref.WAIT_DRIVE,
    Ref.CLAMP_RELEASE,
    Ref.WAIT_DISCHARGE,
    Ref.GATE_PULL_DOWN,
    Ref.RAMP_SERIES,
)
CAPACITORS = (
    Ref.OVERVOLTAGE_FILTER,
    Ref.ROCKER_FILTER,
    Ref.LOW_SUPPLY_FILTER,
    Ref.LOW_SUPPLY_HOLD,
    Ref.COMPARATOR_SUPPLY,
    Ref.WAIT_CAPACITOR,
    Ref.RAMP_CAPACITOR,
    Ref.GATE_HOLD,
)
# A ceramic capacitor may drift by so much over its temperatures, on top of its tolerance: X7R
# (Yageo X7R sheet, V.26, table 12) and X5R (Walsin general purpose sheet of December 2016,
# section 6). It counts where a capacitor decides how fast the switch moves.
CERAMIC_DRIFT = 0.15
# The three large ceramics of the switch, held at up to 4.5 V by a supply of 5.1 V, have lost
# part of their capacitance there. The rest is taken for the whole way up.
BIASED_CAPACITORS = (Ref.ROCKER_FILTER, Ref.COMPARATOR_SUPPLY, Ref.WAIT_CAPACITOR)
BIAS_SHARE = INPUT_4U7.share_left(4.5)


def _most_farads(part: Ref) -> float:
    """What a small capacitor can have at the upper end of its tolerance and its drift."""
    return (1 + CERAMIC_DRIFT) * capacitance(part).maximum


def _least_farads(part: Ref) -> float:
    """The same at the lower end, for a large one under its voltage."""
    share = BIAS_SHARE if part in BIASED_CAPACITORS else 1.0
    return share * (1 - CERAMIC_DRIFT) * capacitance(part).minimum


@dataclass(frozen=True)
class HeatStep:
    """A part of the way out of the chip for its heat, which fills up in its own time."""

    kelvin_per_watt: float
    seconds: float


# How a transistor warms up in a single pulse: at every length of pulse at least as much as the
# worse of both transistors, and at most 1.3 times that. `switch_heat_test.py` has the points.
# From 1 to 10 ms, where the tries on a short are, the SQ4401CEY is the worse one: 0.66 and 2.0 K/W
# (Vishay 62016 Rev. B, page 4, "Safe Operating Area"; its two curves on page 5 say 0.6 and 1.8).
# At 0.1 ms, 0.1 s and 1 s it is the DMP4015SSS: 0.21, 8.2 and 23 K/W (Diodes DS35416 Rev. 12-2,
# figure 11). Figure 13 of that sheet is left out: it has 0.15 K/W at 1 ms, half of what figure 11
# shows, and 0.6 K/W at 0.1 s. For what lies beyond these steps see `KELVIN_PER_WATT` in
# `input_switch.py`.
HEAT_STEPS = (
    HeatStep(0.15, 25e-6),
    HeatStep(0.62, 1e-3),
    HeatStep(5.9, 58e-3),
    HeatStep(22.0, 0.72),
)


@dataclass(frozen=True)
class Transistor:
    """An ngspice VDMOS transistor: how it conducts, its gate, and how it warms up."""

    threshold_volts: float
    gain: float
    source_ohms: float
    drain_ohms: float
    gate_farads: float
    feedback_farads: float
    gate_ohms: float
    heat_steps: tuple[HeatStep, ...] = HEAT_STEPS

    def model(self) -> str:
        """The body diode and the junction are those of the DMP4015SSS (figures 8 and 9)."""
        return (
            f".model input_switch VDMOS(PCHAN Vto={-self.threshold_volts} Kp={self.gain}"
            f" Rs={self.source_ohms} Rd={self.drain_ohms} Rg={self.gate_ohms}"
            f" Cgs={self.gate_farads} Cgdmax={self.feedback_farads} Cgdmin=0.3n A=0.3"
            f" Cjo=1.5n Is=2e-12 Rb=0.003)"
        )


# DMP4015SSS at 25 C, fitted to figures 1 and 3: 6 A at 3.0 V and 29 A at 3.5 V between gate and
# source, and 11 mohm at 4.5 V. That starts 0.6 V above the threshold of the table, which counts
# from 250 uA. Its gate: Ciss without Crss at 5 V and Crss over the voltage (figure 9), and Rg.
TYPICAL_TRANSISTOR = Transistor(2.6, 80, 0.002, 0.002, 4.3e-9, 2.6e-9, 8)
# Both sheets allow a threshold of 1.5 to 2.5 V, half a volt to either side of the typical one.
# The two ends get the most gate capacitance: Ciss of the DMP4015SSS and Crss of the SQ4401CEY
# without a voltage (Vishay, page 3), each a quarter above the typical value, which is what Vishay
# allows its part (page 2). Rg of the DMP4015SSS gets the same quarter; its sheet states no limit.
#
# The highest one has the gain and the resistance of a typical SQ4401CEY, which passes less
# current (page 3, "Transfer Characteristics" and "On-Resistance vs. Drain Current").
HIGH_TRANSISTOR = Transistor(3.1, 68, 0.005, 0.0055, 5.4e-9, 4.9e-9, 10)
# The lowest one is taken to conduct from the threshold of the table on, although a typical one
# needs 0.6 V more, and to have a fifth more gain than a typical DMP4015SSS.
LOW_TRANSISTOR = Transistor(
    LOWEST_THRESHOLD_VOLTS, 96, 0.002, 0.002, 5.4e-9, 4.9e-9, 10
)
TRANSISTORS = (TYPICAL_TRANSISTOR, HIGH_TRANSISTOR, LOW_TRANSISTOR)

# SLCS005AH 5.7: typical delay with 5 mV of overdrive, and 1.3 us in the sheet of the LM393. The
# output sinks 6 mA at the least and 21 mA typically (5.5).
COMPARATOR_SECONDS = 1.3e-6
SINK_AMPS_MIN, SINK_AMPS_TYPICAL = 6e-3, 21e-3
# MMBT3906: the smallest gain between 0.1 and 10 mA (page 2), and a common one.
CLAMP_GAIN_MIN, CLAMP_GAIN_TYPICAL = 60, 180


@dataclass(frozen=True)
class SwitchCorner:
    """One value for each part of the switch, and the limits of its chips."""

    values: Mapping[Ref, float]
    transistor: Transistor = TYPICAL_TRANSISTOR
    clamp_gain: float = CLAMP_GAIN_TYPICAL
    sink_amps: float = SINK_AMPS_TYPICAL
    bias_amps: float = BIAS_AMPS.typical
    # The pin voltages at which the two comparators turn.
    overvoltage_pin_volts: float = REFERENCE_VOLTS.typical
    low_supply_pin_volts: float = REFERENCE_VOLTS.typical
    # Without the diode a supply that is too high does not start the wait.
    wait_diode: bool = True
    # A shorted diode lets a short on +5V empty the supply of the comparators.
    held_by_diode: bool = True

    @classmethod
    def typical(cls) -> SwitchCorner:
        """The parts that the shared contract places."""
        return cls(
            {part: resistance(part).typical for part in RESISTORS}
            | {part: capacitance(part).typical for part in CAPACITORS}
            | {
                part: BIAS_SHARE * capacitance(part).typical
                for part in BIASED_CAPACITORS
            }
        )

    def with_values(self, values: Mapping[Ref, float]) -> SwitchCorner:
        return replace(self, values={**self.values, **values})

    def without(self, part: Ref) -> SwitchCorner:
        """The same after a resistor or a capacitor has lost its joint."""
        return self.with_values({part: 1e-15 if part in CAPACITORS else 1e12})

    def quickest_trip(
        self,
        reference: Spread = REFERENCE_VOLTS,
        offset: Spread = OFFSET_VOLTS,
        bias: Spread = BIAS_AMPS,
    ) -> SwitchCorner:
        """The first to take a supply for too high, with the least to hold a spike.

        Substitutes have other limits, see `input_switch.py`.
        """
        return replace(
            self.with_values(
                {
                    Ref.OVERVOLTAGE_TOP: resistance(Ref.OVERVOLTAGE_TOP).minimum,
                    Ref.OVERVOLTAGE_BOTTOM: resistance(Ref.OVERVOLTAGE_BOTTOM).maximum,
                    Ref.OVERVOLTAGE_FILTER: _least_farads(Ref.OVERVOLTAGE_FILTER),
                }
            ),
            bias_amps=bias.maximum,
            overvoltage_pin_volts=reference.minimum + offset.minimum,
        )

    def latest_trip(
        self, reference: Spread = REFERENCE_VOLTS, offset: Spread = OFFSET_VOLTS
    ) -> SwitchCorner:
        """The last to open when the supply runs away: weak chips and a slow filter."""
        return replace(
            self.with_values(
                {
                    Ref.OVERVOLTAGE_TOP: resistance(Ref.OVERVOLTAGE_TOP).maximum,
                    Ref.OVERVOLTAGE_BOTTOM: resistance(Ref.OVERVOLTAGE_BOTTOM).minimum,
                    Ref.OVERVOLTAGE_FILTER: _most_farads(Ref.OVERVOLTAGE_FILTER),
                }
            ),
            transistor=LOW_TRANSISTOR,
            clamp_gain=CLAMP_GAIN_MIN,
            sink_amps=SINK_AMPS_MIN,
            overvoltage_pin_volts=reference.maximum + offset.maximum,
        )

    def hottest_short(self) -> SwitchCorner:
        """The one that a short on +5V heats most in each try to start again, and most often.

        It is slow through the voltages between off and on, takes the supply for good until that
        lies as low as the tolerances allow, and rests for the shortest time.
        """
        slow = (Ref.RAMP_CAPACITOR, Ref.GATE_HOLD)
        short_rest = (
            Ref.WAIT_CAPACITOR,
            Ref.LOW_SUPPLY_HOLD,
            Ref.LOW_SUPPLY_FILTER,
            Ref.ROCKER_FILTER,
        )
        return replace(
            self.with_values(
                {part: _most_farads(part) for part in slow}
                | {part: _least_farads(part) for part in short_rest}
                | {
                    Ref.GATE_PULL_DOWN: resistance(Ref.GATE_PULL_DOWN).maximum,
                    Ref.LOW_SUPPLY_TOP: resistance(Ref.LOW_SUPPLY_TOP).minimum,
                    Ref.LOW_SUPPLY_BOTTOM: resistance(Ref.LOW_SUPPLY_BOTTOM).maximum,
                }
            ),
            transistor=HIGH_TRANSISTOR,
            clamp_gain=CLAMP_GAIN_MIN,
            sink_amps=SINK_AMPS_MIN,
            low_supply_pin_volts=REFERENCE_VOLTS.minimum + OFFSET_VOLTS.minimum,
        )

    def rows(self, contact: str = "DC 1") -> list[str]:
        """The switch between ``vbus`` and ``five``.

        ``contact`` drives the rocker, 1 for closed. ``warming`` is how much hotter than its
        surroundings the transistor gets by the pulses of up to a second.
        """
        ohms = farads = self.values
        return [
            # Transistor, its ramp and the clamp between its gate and VBUS.
            "Vload drain five 0",
            "Minput drain gate vbus input_switch",
            self.transistor.model(),
            f"Rpulldown gate 0 {ohms[Ref.GATE_PULL_DOWN]}",
            f"Rramp gate ramp {ohms[Ref.RAMP_SERIES]}",
            f"Cramp ramp five {farads[Ref.RAMP_CAPACITOR]}",
            f"Cgate vbus gate {farads[Ref.GATE_HOLD]}",
            "Qclamp gate base vbus clamp",
            (
                f".model clamp PNP(Is=1.4e-15 Bf={self.clamp_gain} Vaf=18.7 Ikf=0.08 Rb=10 Rc=2.5"
                " Re=0.5 Cje=8p Cjc=9.7p Tf=235p Tr=34n)"
            ),
            f"Rrelease base vbus {ohms[Ref.CLAMP_RELEASE]}",
            f"Rovervoltagedrive too_high base {ohms[Ref.OVERVOLTAGE_DRIVE]}",
            f"Rwaitdrive good base {ohms[Ref.WAIT_DRIVE]}",
            # Held supply and reference.
            f"Rchips vbus chips {ohms[Ref.COMPARATOR_FEED]}",
            "Dheld chips held small" if self.held_by_diode else "Rheld chips held 0.1",
            ".model small D(Is=2.5n N=1.75 Rs=0.6 Cjo=4p Tt=5n)",
            f"Cheld held 0 {farads[Ref.COMPARATOR_SUPPLY]}",
            "Bchips held 0 I=0.8m*min(1, max(0, v(held)))",
            f"Rfeed held reference {ohms[Ref.REFERENCE_FEED]}",
            f"Breference reference 0 I=max(0, (v(reference)-{REFERENCE_VOLTS.typical})/0.3)",
            "Creference reference 0 20p",
            # Too high a supply.
            f"Rtop vbus high_sense {ohms[Ref.OVERVOLTAGE_TOP]}",
            f"Rbottom high_sense 0 {ohms[Ref.OVERVOLTAGE_BOTTOM]}",
            f"Cspikes high_sense 0 {farads[Ref.OVERVOLTAGE_FILTER]}",
            *self._comparator(
                "too_high", "reference", "high_sense", self.overvoltage_pin_volts
            ),
            *(["Dwait low_sense too_high small"] if self.wait_diode else []),
            # Rocker, and too low a supply.
            f"Vcontact closed 0 {contact}",
            f"Rseries vbus rocker_supply {ohms[Ref.ROCKER_SERIES]}",
            "Scontact rocker_supply rocker_on closed 0 contact",
            ".model contact sw(vt=0.5 vh=0.1 ron=0.05 roff=100meg)",
            f"Rload rocker_on 0 {ohms[Ref.ROCKER_LOAD]}",
            f"Cknock rocker_on vbus {farads[Ref.ROCKER_FILTER]}",
            f"Rlowtop rocker_on low_sense {ohms[Ref.LOW_SUPPLY_TOP]}",
            f"Rlowbottom low_sense 0 {ohms[Ref.LOW_SUPPLY_BOTTOM]}",
            f"Rshare five low_sense {ohms[Ref.LOW_SUPPLY_OUTPUT_SHARE]}",
            f"Cbounce low_sense 0 {farads[Ref.LOW_SUPPLY_FILTER]}",
            f"Chold good low_sense {farads[Ref.LOW_SUPPLY_HOLD]}",
            *self._comparator(
                "good", "low_sense", "reference", self.low_supply_pin_volts
            ),
            # The wait.
            f"Rdischarge good wait {ohms[Ref.WAIT_DISCHARGE]}",
            f"Cwait wait 0 {farads[Ref.WAIT_CAPACITOR]}",
            # The heat of the transistor.
            "Bheat 0 warming I=max(0, (v(vbus)-v(five))*i(vload))",
            *self._heat_rows(),
        ]

    def _comparator(
        self, output: str, plus: str, minus: str, turns_at_volts: float
    ) -> list[str]:
        """The output pulls down while ``plus`` is below ``minus``.

        The error of the reference and of the comparator is an offset at the inputs, so the
        pin that is compared with the reference turns at ``turns_at_volts``.
        """
        error = turns_at_volts - REFERENCE_VOLTS.typical
        offset = error if minus == "reference" else -error
        alive = "(0.5+0.5*tanh((v(held)-2)*20))"
        pulls = f"(0.5+0.5*tanh((v({output}_late)-0.5)*20))"
        return [
            (
                f"B{output}_seen {output}_seen 0"
                f" V=0.5+0.5*tanh((v({minus})-v({plus})+({offset}))*1000)"
            ),
            f"R{output}_late {output}_seen {output}_late 1k",
            # Half of the way up takes 0.693 time constants.
            f"C{output}_late {output}_late 0 {COMPARATOR_SECONDS / 693}",
            (
                f"B{output} {output} 0"
                f" I={alive}*{pulls}*{self.sink_amps}*tanh(max(v({output}), 0)/0.45)"
            ),
            f"C{output} {output} 0 20p",
            f"I{output}_bias 0 {minus if plus == 'reference' else plus} {self.bias_amps}",
        ]

    def _heat_rows(self) -> list[str]:
        """The steps of the thermal impedance in series, from ``warming`` to ground."""
        steps = self.transistor.heat_steps
        nodes = ["warming", *(f"warm{number}" for number in range(1, len(steps))), "0"]
        return [
            row
            for number, (step, *ends) in enumerate(
                zip(steps, nodes[:-1], nodes[1:], strict=True)
            )
            for row in (
                f"Rwarm{number} {' '.join(ends)} {step.kelvin_per_watt}",
                f"Cwarm{number} {' '.join(ends)} {step.seconds / step.kelvin_per_watt}",
            )
        ]
