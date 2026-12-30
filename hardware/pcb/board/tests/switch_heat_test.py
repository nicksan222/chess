"""The input switch and the LED switch stay cool enough at the most current that each carries.

The calculation takes the thermal resistance of the makers' own test boards, so the first
board has to confirm it. The LED switch that holds back a short gets hotter than here, and only
its own thermal shutdown ends that. The input switch does not hold a short back: it opens, and
tries again. That is simulated in ngspice, and it takes the supply for one with a large output
capacitor (`power/running_board.py`), which feeds each try for a millisecond.
"""

from dataclasses import dataclass, replace
from functools import cache
from math import exp

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.input_switch import (
    JUNCTION_C_MAX,
    KELVIN_PER_WATT,
    LOWEST_THRESHOLD_VOLTS,
    ON_RESISTANCE_OHMS_COOL_MAX,
    ON_RESISTANCE_OHMS_MAX,
)
from pcb.board.power.led_supply import led_limit_amps
from pcb.board.power.running_board import SUPPLY_CAPACITOR, BulkCapacitor
from pcb.board.power.spread import Spread
from pcb.board.power.supply import AMBIENT_C, PATH_AMPS
from pcb.board.power.supply_faults import (
    BENCH_SUPPLY,
    HIGHEST_15W,
    HIGHEST_27W,
    RATED_27W,
    SHORTED_WIRE_OHMS,
    SHORTER_WAIT,
    CurrentLimit,
    lasting_short,
)
from pcb.board.power.switch_model import (
    HEAT_STEPS,
    HIGH_TRANSISTOR,
    LOW_TRANSISTOR,
    TYPICAL_TRANSISTOR,
    HeatStep,
    SwitchCorner,
    Transistor,
)
from shared.components.input_transistor import INPUT_TRANSISTOR
from shared.electronics.references import ComponentReference as Ref


@dataclass(frozen=True)
class Switch:
    """A switch that is fully on: its resistance and the way out for its heat."""

    amps: float
    ohms: float
    kelvin_per_watt: float
    junction_c_max: float = 125.0

    @property
    def junction_c(self) -> float:
        return AMBIENT_C + self.amps**2 * self.ohms * self.kelvin_per_watt

    @property
    def stays_cool(self) -> bool:
        return self.junction_c < self.junction_c_max


INPUT_SWITCH = Switch(PATH_AMPS, ON_RESISTANCE_OHMS_MAX, KELVIN_PER_WATT)
# TI SLVS841G, sections 6.3 to 6.5 (pages 5 and 6), in SOT-23.
LED_SWITCH = Switch(
    led_limit_amps(resistance(Ref.LED_SWITCH_LIMIT)).maximum, 0.135, 182.6
)


def test_the_input_switch_stays_cool_at_the_rating_of_the_supply() -> None:
    assert round(INPUT_SWITCH.junction_c - AMBIENT_C) == 23
    assert INPUT_SWITCH.stays_cool


@pytest.mark.parametrize(
    ("ohms", "warm_factor", "kelvin_per_watt"),
    [
        # Diodes DS35416 Rev. 12-2: page 2, and 1.4 times at 125 C in figure 5.
        (0.015, 1.4, 88.0),
        # Vishay 62016 Rev. B: pages 1 and 2, and 1.24 times at 83 C on page 4.
        (0.023, 1.24, 85.0),
    ],
    ids=["DMP4015SSS", "SQ4401CEY"],
)
def test_neither_transistor_gets_warmer_than_calculated(
    ohms: float, warm_factor: float, kelvin_per_watt: float
) -> None:
    part = Switch(PATH_AMPS, ohms * warm_factor, kelvin_per_watt)
    assert part.junction_c <= INPUT_SWITCH.junction_c


def test_the_input_switch_stands_an_overload_that_only_the_supply_limits() -> None:
    # Said in docs/power.md: nothing on the board stops 5 A from the 27 W supply. At 150 C the
    # SQ4401CEY has 1.53 times its resistance at 25 C (Vishay, page 4), and it stays below.
    hot = Switch(
        RATED_27W.amps,
        ON_RESISTANCE_OHMS_COOL_MAX * 1.53,
        KELVIN_PER_WATT,
        JUNCTION_C_MAX,
    )
    assert hot.stays_cool


def test_the_led_switch_stays_cool_at_its_highest_current_limit() -> None:
    assert round(LED_SWITCH.junction_c - AMBIENT_C) == 11
    assert LED_SWITCH.stays_cool


def test_a_switch_of_higher_resistance_gets_too_hot() -> None:
    assert not replace(INPUT_SWITCH, ohms=0.13).stays_cool


def test_the_smallest_resistor_that_the_maker_allows_heats_the_led_switch_too_much() -> (
    None
):
    limit = led_limit_amps(Spread.exactly(15e3))
    assert not replace(LED_SWITCH, amps=limit.maximum).stays_cool


# What a single pulse of so many seconds does to the junction, in K/W. Of the DMP4015SSS: 125 K over
# the watts of figure 11, the safe operating area (Diodes DS35416 Rev. 12-2, page 4). Of the
# SQ4401CEY: 150 K over the watts of its safe operating area, and the higher one of its two
# curves of the thermal impedance (Vishay 62016 Rev. B, pages 4 and 5).
DMP4015SSS_PULSES = {1e-4: 0.21, 1e-3: 0.30, 10e-3: 1.28, 0.1: 8.2, 1.0: 22.7}
SQ4401CEY_AREA = {1e-4: 0.12, 1e-3: 0.66, 10e-3: 1.97, 0.1: 7.4}
SQ4401CEY_CURVE = {
    1e-3: 0.56,
    3e-3: 1.09,
    10e-3: 1.79,
    30e-3: 3.27,
    0.1: 6.8,
    1.0: 20.3,
}
SHEETS = (DMP4015SSS_PULSES, SQ4401CEY_AREA, SQ4401CEY_CURVE)


@dataclass(frozen=True)
class RealTransistor:
    """One of the two that fit, with the heat curve and the limits of its own sheet.

    `HOTTEST` mixes the worse figures of both, so it is hotter than either of them.
    """

    model: Transistor
    pulses: tuple[dict[float, float], ...]
    kelvin_per_watt: float
    junction_c_max: float


# With the highest threshold and a quarter more gate capacitance and resistance than a typical
# one, like `HIGH_TRANSISTOR`. That one has the gain and the resistance of the SQ4401CEY already,
# and a gate that is no smaller. Steady heat and limits: page 2 of the Diodes sheet, page 1 of the
# Vishay sheet.
DMP4015SSS = RealTransistor(
    replace(
        TYPICAL_TRANSISTOR,
        threshold_volts=HIGH_TRANSISTOR.threshold_volts,
        gate_farads=1.25 * TYPICAL_TRANSISTOR.gate_farads,
        feedback_farads=1.25 * TYPICAL_TRANSISTOR.feedback_farads,
        gate_ohms=1.25 * TYPICAL_TRANSISTOR.gate_ohms,
        heat_steps=(HeatStep(0.2, 7.4e-6), HeatStep(10.0, 0.11), HeatStep(17.0, 0.69)),
    ),
    (DMP4015SSS_PULSES,),
    kelvin_per_watt=88.0,
    junction_c_max=150.0,
)
SQ4401CEY = RealTransistor(
    replace(
        HIGH_TRANSISTOR,
        heat_steps=(
            HeatStep(0.46, 0.43e-3),
            HeatStep(0.89, 4.1e-3),
            HeatStep(20.0, 0.27),
        ),
    ),
    (SQ4401CEY_AREA, SQ4401CEY_CURVE),
    kelvin_per_watt=85.0,
    junction_c_max=175.0,
)
REAL_TRANSISTORS = {"DMP4015SSS": DMP4015SSS, "SQ4401CEY": SQ4401CEY}
# Another SO-8 transistor for 40 V, with a chip that warms up faster (AOS AO4485 Rev 1, figure 11).
SMALL_CHIP = (
    HeatStep(6.37, 2e-3),
    HeatStep(0.15, 10e-3),
    HeatStep(15.12, 0.2),
    HeatStep(9.35, 1.0),
)


def pulse_kelvin_per_watt(steps: tuple[HeatStep, ...], seconds: float) -> float:
    """What a pulse of even power does to the junction."""
    return sum(
        step.kelvin_per_watt * (1 - exp(-seconds / step.seconds)) for step in steps
    )


def shares(
    steps: tuple[HeatStep, ...], sheets: tuple[dict[float, float], ...]
) -> list[float]:
    """The heat of the steps at each point of the sheets, where the worst of these has 1."""
    return [
        pulse_kelvin_per_watt(steps, seconds)
        / max(sheet.get(seconds, 0.0) for sheet in sheets)
        for seconds in {seconds for sheet in sheets for seconds in sheet}
    ]


def test_the_modelled_transistor_warms_up_like_the_worse_of_both_sheets() -> None:
    found = shares(HEAT_STEPS, SHEETS)
    assert min(found) >= 1.0
    assert max(found) < 1.3


@pytest.mark.parametrize("name", REAL_TRANSISTORS)
def test_each_transistor_on_its_own_warms_up_like_its_own_sheet(name: str) -> None:
    part = REAL_TRANSISTORS[name]
    found = shares(part.model.heat_steps, part.pulses)
    assert min(found) >= 1.0
    assert max(found) < 1.1


TYPICAL = SwitchCorner.typical()
HOTTEST = TYPICAL.hottest_short()
SWITCHES = {
    "typical": TYPICAL,
    "hottest": HOTTEST,
    "low threshold": replace(HOTTEST, transistor=LOW_TRANSISTOR),
}
SUPPLIES = {
    # The current limit that docs/bring-up.md sets before the builder makes such a short.
    "bench supply": replace(BENCH_SUPPLY, amps=2.0),
    "15 W supply": HIGHEST_15W,
    "27 W supply": HIGHEST_27W,
}
# The output capacitors of a supply that each real transistor stands: both ends of the range, with
# the most resistance in series. Less resistance heats it less.
REAL_CAPACITORS = (BulkCapacitor(100e-6, 0.1), BulkCapacitor(3000e-6, 0.1))
# Which one is the hottest depends on the supply.
LASTING_SHORTS_OHMS = (SHORTED_WIRE_OHMS, 0.1, 0.2, 0.3)


def _junction_c(
    switch: SwitchCorner,
    supply: CurrentLimit,
    short_ohms: float,
    shorter_wait: float = SHORTER_WAIT,
    kelvin_per_watt: float = KELVIN_PER_WATT,
) -> float:
    """The hottest moment of a short on +5V that nobody removes.

    Each try finds in the transistor what the tries before it have left. A step of the thermal
    impedance keeps the heat of a try as warmth and loses it in its own time. What lies beyond
    the steps, the way to the air, sees the average of many tries.
    """
    short = lasting_short(switch, supply, short_ohms, shorter_wait)
    steps = switch.transistor.heat_steps
    # The share that is left of a try when the next one begins, and so of all before it.
    kept = {step: exp(-short.period_seconds / step.seconds) for step in steps}
    left = sum(
        step.kelvin_per_watt * short.joules / step.seconds * share / (1 - share)
        for step, share in kept.items()
    )
    slow = kelvin_per_watt - sum(step.kelvin_per_watt for step in steps)
    watts = short.joules / short.period_seconds
    return AMBIENT_C + short.warming_kelvin + left + slow * watts


def lasting_short_c(switch: SwitchCorner, supply: CurrentLimit) -> float:
    """The same for the short that heats the transistor most."""
    return max(_junction_c(switch, supply, ohms) for ohms in LASTING_SHORTS_OHMS)


@cache
def hottest_mix_c(supply: CurrentLimit) -> float:
    """The same for `HOTTEST`, which several documents name."""
    return lasting_short_c(HOTTEST, supply)


@cache
def real_transistor_c(name: str, supply: CurrentLimit) -> float:
    """The same for one real transistor, with every other part at its worst."""
    part = REAL_TRANSISTORS[name]
    switch = replace(HOTTEST, transistor=part.model)
    return max(
        _junction_c(switch, supply, ohms, kelvin_per_watt=part.kelvin_per_watt)
        for ohms in LASTING_SHORTS_OHMS
    )


@pytest.mark.parametrize("corner", SWITCHES)
@pytest.mark.parametrize("supply", SUPPLIES)
def test_a_short_that_stays_does_not_overheat_the_input_switch(
    supply: str, corner: str
) -> None:
    # Said in docs/power.md, for both approved supplies at their strongest.
    assert lasting_short_c(SWITCHES[corner], SUPPLIES[supply]) < JUNCTION_C_MAX


@pytest.mark.parametrize("farads", [300e-6, 3000e-6])
def test_that_holds_for_nearly_every_output_capacitor_of_the_supply(
    farads: float,
) -> None:
    # No sheet states it. docs/pcb-assumptions.md names this range.
    capacitor = replace(SUPPLY_CAPACITOR, farads=farads)
    supply = replace(HIGHEST_27W, capacitor=capacitor)
    assert hottest_mix_c(supply) < JUNCTION_C_MAX


@pytest.mark.parametrize(
    "capacitor", REAL_CAPACITORS, ids=["small capacitor", "large capacitor"]
)
@pytest.mark.parametrize("name", REAL_TRANSISTORS)
def test_a_real_transistor_stands_a_wider_range_of_supplies(
    name: str, capacitor: BulkCapacitor
) -> None:
    # The mix would not stand so much resistance. docs/pcb-assumptions.md has the figures.
    supply = replace(HIGHEST_27W, capacitor=capacitor)
    assert real_transistor_c(name, supply) < REAL_TRANSISTORS[name].junction_c_max


def test_a_small_chip_would_overheat() -> None:
    # So the part warns against one, although such a chip carries the 3 A as well.
    small = replace(HOTTEST.transistor, heat_steps=SMALL_CHIP)
    switch = replace(HOTTEST, transistor=small)
    assert lasting_short_c(switch, HIGHEST_27W) > JUNCTION_C_MAX


def test_a_shorter_wait_would_overheat_it() -> None:
    # `faults_in_time_test.py` has the switch without any wait.
    shorter = HOTTEST.values[Ref.WAIT_CAPACITOR] / 10
    hasty = HOTTEST.with_values({Ref.WAIT_CAPACITOR: shorter})
    assert lasting_short_c(hasty, HIGHEST_27W) > JUNCTION_C_MAX


def test_the_shorter_wait_of_the_simulation_errs_on_the_safe_side() -> None:
    # The whole wait would take minutes. One that is shorter still reads a little hotter.
    usual = _junction_c(HOTTEST, HIGHEST_27W, 0.1)
    shorter = _junction_c(HOTTEST, HIGHEST_27W, 0.1, 2 * SHORTER_WAIT)
    assert 0 < shorter - usual < 4


def test_a_short_that_stays_shows_about_three_pulses_a_second() -> None:
    # docs/bring-up.md lets the builder count them.
    short = lasting_short(TYPICAL, SUPPLIES["bench supply"], SHORTED_WIRE_OHMS)
    assert 0.3 < short.period_seconds < 0.4


def test_the_part_warns_against_the_transistors_that_do_not_fit() -> None:
    # Every simulation with a low threshold takes this one, and every one of the heat these steps.
    warnings = " ".join(INPUT_TRANSISTOR.sourcing.substitutes)
    assert f"threshold can be below {LOWEST_THRESHOLD_VOLTS} V" in warnings
    kelvin_per_watt = pulse_kelvin_per_watt(HEAT_STEPS, 10e-3)
    assert f"pulse of 10 ms heats by more than {kelvin_per_watt:.0f} K/W" in warnings
    assert pulse_kelvin_per_watt(SMALL_CHIP, 10e-3) > 3 * kelvin_per_watt
