"""A supply whose voltage runs away must be cut off before +5V destroys the Pi.

Simulated in ngspice from a slow climb to a step, because the filter of the over-voltage pin
lets the voltage run on for a moment. `power/running_board.py` lists what the model leaves out.
"""

from itertools import product

import pytest

from pcb.board.power.input_switch import (
    DRAIN_SOURCE_VOLTS_MAX,
    LM393_OFFSET_VOLTS,
    SUBSTITUTE_REFERENCE_VOLTS,
)
from pcb.board.power.running_board import CABLES_HENRY
from pcb.board.power.supply import HIGHEST_AT_PLUG
from pcb.board.power.supply_faults import (
    CHIP_VOLTS_ABSOLUTE_MAX,
    CLIMB_END_VOLTS,
    NEW_BULK,
    PI_VOLTS_ABSOLUTE_MAX,
    RUNAWAY_STARTS,
    USB_CLIMBS,
    WORN_AND_COLD_BULK,
    Climb,
    highest_runaway_volts,
    jump_peaks,
    runaway_program,
)
from pcb.board.power.switch_model import SwitchCorner
from pcb.board.power.usb_inrush import WRONG_SUPPLY_VOLTS
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.sk9822 import SUPPLY_ABSOLUTE_MAX_VOLTS


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
def test_the_input_switch_opens_before_five_volts_gets_too_high_for_the_pi(
    cable_henry: float,
) -> None:
    # A new C1, and one that is only worn or only cold, hold +5V lower than this one.
    highest = highest_runaway_volts(
        WORN_AND_COLD_BULK, USB_CLIMBS, cable_henry=cable_henry
    )
    assert highest < PI_VOLTS_ABSOLUTE_MAX


def test_the_latest_substitutes_open_it_in_time_too() -> None:
    # Of the reference and of the comparators together, with the cable that lifts +5V most.
    switch = SwitchCorner.typical().latest_trip(
        SUBSTITUTE_REFERENCE_VOLTS, LM393_OFFSET_VOLTS
    )
    for start, climb in product(RUNAWAY_STARTS, USB_CLIMBS):
        program = runaway_program(
            switch, WORN_AND_COLD_BULK, Climb(start, climb), leds_on=False
        )
        run_program(program.expect("volts", start.volts, PI_VOLTS_ABSOLUTE_MAX))


def test_a_slower_filter_on_the_overvoltage_pin_is_noticed() -> None:
    highest = highest_runaway_volts(NEW_BULK, USB_CLIMBS, filter_farads=10e-9)
    assert highest > PI_VOLTS_ABSOLUTE_MAX


def test_the_voltage_at_which_the_climb_ends_does_not_matter() -> None:
    switch = SwitchCorner.typical().latest_trip()

    def peak(end_volts: float) -> float:
        climb = Climb(HIGHEST_AT_PLUG, max(USB_CLIMBS), end_volts)
        program = runaway_program(switch, WORN_AND_COLD_BULK, climb, leds_on=False)
        return run_program(program.expect("volts", 5, 9))["result_volts"]

    assert abs(peak(WRONG_SUPPLY_VOLTS) - peak(CLIMB_END_VOLTS)) < 2e-3


def test_a_supply_that_jumps_is_too_fast_for_the_pi_and_for_the_input_switch() -> None:
    # Said in docs/power.md. No USB supply may change its voltage so fast.
    peaks = jump_peaks()
    assert peaks.five_volts > CHIP_VOLTS_ABSOLUTE_MAX
    assert peaks.across_switch > DRAIN_SOURCE_VOLTS_MAX


def test_lit_leds_are_not_protected_from_a_runaway_supply() -> None:
    # The open risk in docs/power.md: the input switch opens later than the LEDs need.
    highest = highest_runaway_volts(NEW_BULK, USB_CLIMBS, leds_on=True)
    assert highest > SUPPLY_ABSOLUTE_MAX_VOLTS
