"""The input switch: what its data sheets promise, and the voltages at which it moves.

    VBUS --- P-channel transistor --- +5V
               gate
                |--- resistor to ground: switches it on, slowly
                |--- PNP transistor to VBUS: switches it off, at once

Two comparators hold the PNP transistor on: one while the supply is too high, one while it is
too low or the rocker is open. The second one also starts a wait, so the switch is off
until a plugged-in supply has been good for a while, and rests between two tries on a short.

Sheets of the transistor, for the approved one and the substitute: Diodes DMP4015SSS, DS35416
Rev. 12-2, and Vishay SQ4401CEY, 62016 Rev. B. Each figure is the one of both that is worse for
the question, so either may be fitted. The others: onsemi TLV431BSN1T1G, TLV431A/D Rev. 28
(reference), TI LM393B, SLCS005AH (comparators), onsemi MMBT3906LT1/D Rev. 11 (PNP transistor).
"""

from __future__ import annotations

from dataclasses import dataclass

from shared.electronics.references import ComponentReference as Ref

from .contract import resistance
from .spread import Spread, worst_case

# Vref over -40 to 85 C, and the input offset (VIO) and bias current (IB) of the comparators
# over the same temperatures. The bias current flows out of the pin.
REFERENCE_VOLTS = Spread(1.228, 1.240, 1.252)
OFFSET_VOLTS = Spread(-0.004, 0.0, 0.004)
BIAS_AMPS = Spread(0.0, 3.5e-9, 50e-9)
# The same for the substitutes, over 0 to 70 C. The references of Diodes and TI have equal limits
# (TLV431B, DS32088 Rev. 9, page 3; TLV431BC, SLVS139Z 5.7). The comparators: the LM393A of ST,
# with the offset of the approved one, and the plain LM393 of ST and onsemi (DS0443 Rev. 17,
# table 3; LM393/D Rev. 35).
SUBSTITUTE_REFERENCE_VOLTS = Spread(1.227, 1.240, 1.253)
LM393A_BIAS_AMPS = Spread(0.0, 20e-9, 300e-9)
LM393_OFFSET_VOLTS = Spread(-0.009, 0.0, 0.009)
LM393_BIAS_AMPS = Spread(0.0, 25e-9, 400e-9)
# With less current the reference may not hold its voltage: 80 uA in the sheets of onsemi (page
# 3) and Diodes (page 3), 100 uA in that of TI (TLV431B, SLVS139Z 5.7).
REFERENCE_AMPS_MIN = 100e-6
# All these sheets state the voltage of the reference at this current, and the most that it may
# change by for each ampere less. This board gives it far less. The windows below leave that out:
# `reference_loss_volts` says what it may cost.
REFERENCE_SHEET_AMPS = 10e-3
REFERENCE_OHMS_MAX = 0.4

# RDS(on) with 4.5 V at the gate and 25 C: the typical value of the DMP4015SSS, which has the lower
# one (Diodes, page 2), and the most of the SQ4401CEY, which has the higher one (Vishay, page 2).
ON_RESISTANCE_OHMS_TYPICAL = 0.009
ON_RESISTANCE_OHMS_COOL_MAX = 0.023
# The SQ4401CEY has 1.24 times that at the 83 C to which 3 A bring it, and 3 % more if the lowest
# supply that starts the board gives its gate only 4.4 V (page 4, the curves for 4.5 V and for
# the gate voltage).
WARM_FACTOR = 1.28
ON_RESISTANCE_OHMS_MAX = ON_RESISTANCE_OHMS_COOL_MAX * WARM_FACTOR
# The lowest threshold of both, at 250 uA.
LOWEST_THRESHOLD_VOLTS = 1.5
# Absolute maximum ratings, the lower one of both.
DRAIN_SOURCE_VOLTS_MAX = 40.0
GATE_SOURCE_VOLTS_MAX = 20.0
JUNCTION_C_MAX = 150.0
# Steady, the DMP4015SSS on nothing but the smallest pads (page 2, note 5). With 1 square inch of
# 2 oz copper it has 70 K/W, and the SQ4401CEY 85 K/W. The sheet contradicts itself: the steady
# line ("DC") of figure 11 means about 103 K/W on the same pads. The value of the table is taken
# all the same, because this board has more copper there: the drains lie on about 160 mm2 of +5V
# on top, and four planes run below. The first board has to confirm it.
KELVIN_PER_WATT = 88.0
# The comparators may see so much at their supply, inputs and outputs, and so little below
# ground. The substitutes stand 36 V. An input may go lower as long as a resistor holds its
# current below this limit (5.1, IIK). The sheets of the substitutes give no such current; that
# of onsemi shows an input behind resistors that a diode holds at -0.6 V (LM393/D, figure 8).
COMPARATOR_VOLTS_MAX = 36.0
COMPARATOR_VOLTS_MIN = -0.3
COMPARATOR_INPUT_AMPS_MAX = 50e-3
# Below this supply they no longer work (5.2). One input may be near the supply while the other
# is low, but where both are equal they have to stay so far below it, at 25 C a quarter less (5.5
# and its note 1). The sheets of the substitutes say the same.
COMPARATOR_SUPPLY_VOLTS_MIN = 2.0
COMPARATOR_HEADROOM_VOLTS = 2.0


def comparator_supply_volts(supply_volts: float) -> float:
    """The least supply of the comparators, behind D2 and R47, while the board runs.

    A 1N4148W takes at most 0.715 V at 1 mA (Diodes DS30086 Rev. 32, page 2), and some 0.05 V more
    at 0 C. The comparators draw at most 1 mA through it (onsemi LM393/D, page 3, and ST; that of
    TI needs less), and the reference the rest.
    """
    diode_volts, amps = 0.715 + 0.05, 1.2e-3
    return supply_volts - diode_volts - resistance(Ref.COMPARATOR_FEED).maximum * amps


def reference_amps(held_volts: float) -> float:
    """The least current of the reference while the comparators have this supply."""
    highest = SUBSTITUTE_REFERENCE_VOLTS.maximum
    return (held_volts - highest) / resistance(Ref.REFERENCE_FEED).maximum


def reference_loss_volts(supply_volts: float) -> float:
    """The most that the reference may stay below its sheet while the board runs."""
    amps = reference_amps(comparator_supply_volts(supply_volts))
    return REFERENCE_OHMS_MAX * (REFERENCE_SHEET_AMPS - amps)


@dataclass(frozen=True)
class SupplyThresholds:
    """The supply voltage above which the switch closes, and below which it opens again."""

    rising: Spread
    falling: Spread


def overvoltage_window(
    top: Spread,
    bottom: Spread,
    reference: Spread = REFERENCE_VOLTS,
    offset: Spread = OFFSET_VOLTS,
    bias: Spread = BIAS_AMPS,
) -> Spread:
    """The input voltages at which the switch opens because the supply is too high."""

    def input_volts(
        reference: float, offset: float, bias: float, top: float, bottom: float
    ) -> float:
        pin = reference + offset
        return pin + top * (pin / bottom - bias)

    return worst_case(input_volts, reference, offset, bias, top, bottom)


def approved_overvoltage_window() -> Spread:
    """The same for the parts that the shared contract places."""
    return overvoltage_window(
        resistance(Ref.OVERVOLTAGE_TOP), resistance(Ref.OVERVOLTAGE_BOTTOM)
    )
