"""A live source of 6 to 20 V that is plugged in must harm nothing on the board.

A USB-C charger that follows the standard starts at 5 V. These are sources that do not: an
adapter with a round plug, or a faulty charger. The input switch stays open for them, so the
danger is the ringing at the moment of plugging in, and a plug that loses contact for a moment.
Simulated in ngspice and not measured; `power/usb_inrush.py` lists what the model leaves out.
"""

from dataclasses import replace

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.input_switch import (
    COMPARATOR_INPUT_AMPS_MAX,
    COMPARATOR_VOLTS_MAX,
    COMPARATOR_VOLTS_MIN,
    DRAIN_SOURCE_VOLTS_MAX,
    GATE_SOURCE_VOLTS_MAX,
    approved_overvoltage_window,
)
from pcb.board.power.running_board import CABLE_HENRY, CABLES_HENRY, SHORT_CABLE_HENRY
from pcb.board.power.supply_faults import CHIP_VOLTS_ABSOLUTE_MAX, PI_FLOOR_VOLTS
from pcb.board.power.switch_model import (
    HIGH_TRANSISTOR,
    LOW_TRANSISTOR,
    SwitchCorner,
    Transistor,
)
from pcb.board.power.usb_input import InputCorner, UsbInput
from pcb.board.power.usb_inrush import (
    WRONG_SUPPLY_VOLTS,
    bouncing_plug_program,
    plug_program,
    shorted_supply_program,
)
from pcb.harness.base.spice.render.program import SpiceProgram, run_program
from shared.electronics.references import ComponentReference as Ref

INPUT = UsbInput.approved().hardest_ringing()
# The last one to notice, with a transistor that conducts at the lowest gate voltage.
SWITCH = SwitchCorner.typical().latest_trip()
# Just above the trip window, the fixed voltages of USB Power Delivery, and the highest one 5 %
# high.
HIGHEST_VOLTS = 1.05 * WRONG_SUPPLY_VOLTS
SOURCES = (5.75, 6.0, 9.0, 12.0, 15.0, WRONG_SUPPLY_VOLTS, HIGHEST_VOLTS)
# Assumed: how long a plug loses contact while it is moved in the socket.
GAPS_SECONDS = (0.1e-3, 1e-3, 5e-3, 20e-3)


def harms(program: SpiceProgram) -> set[str]:
    """What the source takes out of its limits, among the input, the gate and ``+5V``."""
    limits = {
        "vbus": min(COMPARATOR_VOLTS_MAX, DRAIN_SOURCE_VOLTS_MAX),
        "gate": GATE_SOURCE_VOLTS_MAX,
        # A Pi that is off and gets less than the lowest warning voltage does not start.
        "five": PI_FLOOR_VOLTS,
    }
    for name in limits:
        program.expect(name, 0, 1000)
    results = run_program(program)
    return {name for name, limit in limits.items() if results[f"result_{name}"] > limit}


def test_every_wrong_source_is_above_the_window() -> None:
    assert approved_overvoltage_window().maximum < min(SOURCES)


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
def test_no_wrong_source_harms_anything_when_it_is_plugged_in(
    cable_henry: float,
) -> None:
    for volts in SOURCES:
        assert not harms(plug_program(INPUT, SWITCH, volts, cable_henry))


@pytest.mark.parametrize("transistor", [LOW_TRANSISTOR, HIGH_TRANSISTOR])
@pytest.mark.parametrize("gap", GAPS_SECONDS)
def test_a_wrong_source_that_loses_contact_harms_nothing(
    gap: float, transistor: Transistor
) -> None:
    switch = replace(SWITCH, transistor=transistor)
    for henry in (SHORT_CABLE_HENRY, CABLE_HENRY):
        program = bouncing_plug_program(INPUT, switch, WRONG_SUPPLY_VOLTS, gap, henry)
        assert not harms(program)


BROKEN_RESISTOR = replace(INPUT, damping_ohms=1e6)
BRIDGED_RESISTOR = replace(INPUT, damping_ohms=1e-3)
NO_CLAMP = replace(INPUT, clamp_volts=1000.0)


@pytest.mark.parametrize(
    "usb",
    [BROKEN_RESISTOR, BRIDGED_RESISTOR, NO_CLAMP],
    ids=["R33 broken", "R33 bridged", "D1 broken"],
)
@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
def test_one_broken_part_at_the_socket_harms_no_other(
    usb: InputCorner, cable_henry: float
) -> None:
    """The pulse of a live plug may break an ordinary resistor in the place of R33."""
    assert not harms(plug_program(usb, SWITCH, HIGHEST_VOLTS, cable_henry))


def test_without_both_the_clamp_and_the_damping_the_input_rings_too_high() -> None:
    bare = replace(BRIDGED_RESISTOR, clamp_volts=1000.0)
    assert harms(plug_program(bare, SWITCH, HIGHEST_VOLTS, CABLE_HENRY)) == {"vbus"}


def test_a_gate_that_is_tied_to_its_ramp_follows_the_plug() -> None:
    # Without the resistor the ramp capacitor holds the gate down, and the switch conducts.
    tied = SWITCH.with_values({Ref.RAMP_SERIES: 1e-2})
    program = plug_program(INPUT, tied, WRONG_SUPPLY_VOLTS, SHORT_CABLE_HENRY)
    assert harms(program) == {"five"}


def test_without_the_wait_a_loose_plug_lets_the_wrong_source_through() -> None:
    hasty = replace(SWITCH, wait_diode=False)
    program = bouncing_plug_program(
        INPUT, hasty, WRONG_SUPPLY_VOLTS, 5e-3, SHORT_CABLE_HENRY
    )
    program.expect("five", CHIP_VOLTS_ABSOLUTE_MAX, 100)
    run_program(program)


# Assumed for the substitutes of the comparators, whose sheets give no current.
SMALL_AMPS = 1e-3


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
def test_a_source_that_becomes_a_short_takes_little_out_of_a_comparator(
    cable_henry: float,
) -> None:
    """With an open rocker the pin goes below ground, and the resistor in front of it helps."""
    program = shorted_supply_program(INPUT, SWITCH, HIGHEST_VOLTS, cable_henry)
    program.expect("rocker_on", -2 * HIGHEST_VOLTS, -0.9 * HIGHEST_VOLTS)
    program.expect("low_sense", -2 * HIGHEST_VOLTS, COMPARATOR_VOLTS_MIN)
    lowest = run_program(program)["result_rocker_on"]
    amps = -lowest / resistance(Ref.LOW_SUPPLY_TOP).minimum
    assert amps < min(SMALL_AMPS, COMPARATOR_INPUT_AMPS_MAX)
