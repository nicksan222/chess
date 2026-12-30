"""The rocker must switch the board on at any normal supply, once per movement.

The thresholds are calculated from the limits of the comparators and their reference. The
contact movements run in ngspice with typical parts. The maker of the rocker states no bounce
time, so the chatter and the knock are assumptions.
"""

from dataclasses import replace
from itertools import accumulate, repeat

import pytest

from pcb.board.power.contract import rated_watts
from pcb.board.power.input_damping import USB_VOLTS_MAX
from pcb.board.power.input_switch import (
    LM393_BIAS_AMPS,
    LM393_OFFSET_VOLTS,
    SUBSTITUTE_REFERENCE_VOLTS,
    SupplyThresholds,
)
from pcb.board.power.rocker import (
    RockerNetwork,
    contact_program,
    load_watts,
    rocker_thresholds,
    series_watts,
)
from pcb.board.power.spread import Spread
from pcb.board.power.supply import (
    HIGHEST_AT_PLUG,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    PI_3B_PEAK_AMPS,
    SupplyCase,
    rail_voltages,
)
from pcb.board.power.switch_model import LOW_TRANSISTOR, TRANSISTORS, Transistor
from pcb.board.power.usb_inrush import WRONG_SUPPLY_VOLTS
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

APPROVED = RockerNetwork.approved()
# Assumed: a jolt opens the closed contact for this long.
KNOCK_SECONDS = 0.2e-3
# Yageo RC_L V.12 (2022-08-02), p5 and p6 Table 2: what the ordinary sizes may carry.
WATTS_OF_AN_0805 = 0.125
WATTS_OF_AN_ORDINARY_1206 = 0.25

CLOSED_AT = 1e-3
RUNNING_AT = 1.0
# Assumed: 5 ms of chatter, open and closed for 0.25 ms each, ending closed.
CHATTER = tuple(accumulate(repeat(0.25e-3, 20), initial=CLOSED_AT))
KNOCK = (CLOSED_AT, RUNNING_AT, RUNNING_AT + KNOCK_SECONDS)
SUPPLIES = [LOWEST_BEHIND_CABLE, NOMINAL, HIGHEST_AT_PLUG]
SUPPLY_NAMES = ["lowest", "nominal", "highest"]


def works_on_the_weakest_supply(limits: SupplyThresholds) -> bool:
    """The unloaded supply starts the board, and the full load does not stop it again."""
    loaded = rail_voltages(LOWEST_BEHIND_CABLE, PI_3B_PEAK_AMPS, LED_FRAME_AMPS_MAX)
    return (
        limits.rising.maximum < LOWEST_BEHIND_CABLE.volts
        and limits.falling.maximum < loaded.socket
    )


def test_the_weakest_supply_starts_the_board_and_keeps_it_running() -> None:
    assert works_on_the_weakest_supply(rocker_thresholds(APPROVED))
    higher_divider = replace(APPROVED, top=Spread.within(56e3, 0.01))
    assert not works_on_the_weakest_supply(rocker_thresholds(higher_divider))


def test_the_thresholds_are_those_of_a_calculation_by_hand() -> None:
    # The pin sees 27 / 74 of the contact, and that is 0.82 of the supply. The share of +5V
    # lifts the pin by about a tenth.
    limits = rocker_thresholds(APPROVED)
    assert [round(limits.rising.typical, 1), round(limits.falling.typical, 1)] == [
        4.3,
        3.8,
    ]


def test_the_substitutes_start_the_board_on_the_weakest_supply_too() -> None:
    # The LM393A of ST lies between this LM393 and the approved comparator.
    limits = rocker_thresholds(
        APPROVED, SUBSTITUTE_REFERENCE_VOLTS, LM393_OFFSET_VOLTS, LM393_BIAS_AMPS
    )
    assert works_on_the_weakest_supply(limits)


def test_twenty_volts_on_the_plug_do_not_overload_the_rocker_resistors() -> None:
    load = load_watts(APPROVED, WRONG_SUPPLY_VOLTS)
    assert round(load.maximum, 2) == 0.27
    assert load.typical > WATTS_OF_AN_ORDINARY_1206
    assert load.maximum < rated_watts(Ref.ROCKER_LOAD)
    series = series_watts(APPROVED, WRONG_SUPPLY_VOLTS)
    assert round(series.maximum, 3) == 0.062
    assert series.maximum < rated_watts(Ref.ROCKER_SERIES)


def survives_a_grounded_lead(series: Spread, rated_watts: float) -> bool:
    """A pinched lead that touches ground puts the whole supply on this resistor."""
    return USB_VOLTS_MAX**2 / series.minimum < rated_watts


def test_a_grounded_rocker_lead_does_not_overload_the_series_resistor() -> None:
    rated = rated_watts(Ref.ROCKER_SERIES)
    assert survives_a_grounded_lead(APPROVED.series, rated)
    assert not survives_a_grounded_lead(APPROVED.series, WATTS_OF_AN_0805)


@pytest.mark.parametrize("case", SUPPLIES, ids=SUPPLY_NAMES)
@pytest.mark.parametrize("transistor", TRANSISTORS)
def test_the_board_starts_once_through_a_chattering_contact(
    transistor: Transistor, case: SupplyCase
) -> None:
    run_program(
        contact_program(CHATTER, case.volts, transistor=transistor)
        .expect("on", CHATTER[-1] + 0.1, CHATTER[-1] + 1.0)
        .expect("restarts", 0, 1e-6)
        .expect("left", 0.95 * case.volts, case.volts)
    )


@pytest.mark.parametrize("case", SUPPLIES, ids=SUPPLY_NAMES)
def test_a_short_loss_of_contact_leaves_five_volts_alone(case: SupplyCase) -> None:
    program = contact_program(KNOCK, case.volts)
    run_program(program.expect("lowest", 0.95 * case.volts, case.volts))


def test_without_the_filter_the_knock_would_switch_the_board_off() -> None:
    program = contact_program(KNOCK, NOMINAL.volts, {Ref.ROCKER_FILTER: 1e-12})
    with pytest.raises(ValueError, match="ASSERTION FAILED: result_lowest below"):
        run_program(program.expect("lowest", 0.95 * NOMINAL.volts, NOMINAL.volts))


@pytest.mark.parametrize("case", SUPPLIES, ids=SUPPLY_NAMES)
@pytest.mark.parametrize("transistor", TRANSISTORS)
def test_opening_the_rocker_turns_the_board_off_for_good(
    transistor: Transistor, case: SupplyCase
) -> None:
    moves = (CLOSED_AT, RUNNING_AT)
    program = contact_program(moves, case.volts, transistor=transistor)
    run_program(
        program.expect("off", RUNNING_AT, RUNNING_AT + 0.05).expect(
            "left_amps", 0, 1e-3
        )
    )


def test_a_contact_that_chatters_when_it_opens_does_not_start_the_board_again() -> None:
    opening = tuple(accumulate(repeat(0.25e-3, 20), initial=RUNNING_AT))
    program = contact_program(
        (CLOSED_AT, *opening), NOMINAL.volts, transistor=LOW_TRANSISTOR
    )
    run_program(program.expect("restarts", 0, 1e-6).expect("left_amps", 0, 1e-3))
