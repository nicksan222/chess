"""What the parts of the input switch do that act only for a moment.

`power/single_faults.py` asks only whether each of these parts is there, because no steady
voltage depends on them. Simulated in ngspice: with the part the board stays within its limits,
and without it, it does not. So a part that no longer matters is found here too.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace

import pytest

from pcb.board.power.input_switch import (
    COMPARATOR_SUPPLY_VOLTS_MIN,
    JUNCTION_C_MAX,
    KELVIN_PER_WATT,
)
from pcb.board.power.running_board import SHORT_CABLE_HENRY
from pcb.board.power.supply import AMBIENT_C, NOMINAL
from pcb.board.power.supply_faults import (
    PI_FLOOR_VOLTS,
    PI_VOLTS_ABSOLUTE_MAX,
    RATED_27W,
    WEAK_15W,
    WORN_AND_COLD_BULK,
    Climb,
    five_volt_short_program,
    lasting_short_program,
    runaway_program,
)
from pcb.board.power.switch_model import SwitchCorner
from pcb.board.power.usb_input import UsbInput
from pcb.board.power.usb_inrush import (
    WRONG_SUPPLY_VOLTS,
    FiveVoltRail,
    bouncing_plug_program,
    plug_program,
    start_program,
)
from pcb.harness.base.spice.render.program import SpiceProgram, run_program
from shared.electronics.references import ComponentReference as Ref

TYPICAL = SwitchCorner.typical()
LATEST = TYPICAL.latest_trip()
INPUT = UsbInput.approved().hardest_ringing()
SHORTED_OHMS = 1e-2


def _measured(program: SpiceProgram, name: str) -> float:
    return run_program(program.expect(name, 0, 1e4))[f"result_{name}"]


def _plugged(switch: SwitchCorner) -> float:
    """The highest +5V while 20 V are plugged in."""
    program = plug_program(INPUT, switch, WRONG_SUPPLY_VOLTS, SHORT_CABLE_HENRY)
    return _measured(program, "five")


def _loose(switch: SwitchCorner) -> float:
    """The highest +5V while the plug of 20 V loses contact."""
    program = bouncing_plug_program(
        INPUT, switch, WRONG_SUPPLY_VOLTS, 5e-3, SHORT_CABLE_HENRY
    )
    return _measured(program, "five")


def _runs_away(switch: SwitchCorner) -> float:
    """The highest +5V while the supply climbs as fast as USB allows."""
    climb = Climb(NOMINAL, 30e3)
    program = runaway_program(switch, WORN_AND_COLD_BULK, climb, leds_on=False)
    return _measured(program, "volts")


def _starts(switch: SwitchCorner) -> float:
    """The peak current from the supply during a start."""
    program = start_program(FiveVoltRail.approved(), switch, NOMINAL, 100.0)
    return _measured(program, "amps")


def _holds(switch: SwitchCorner) -> float:
    """What still flows after a short on +5V."""
    return _measured(five_volt_short_program(switch, RATED_27W), "held_amps")


def _sags(switch: SwitchCorner) -> float:
    """What a short on +5V takes off the supply of the comparators."""
    return NOMINAL.volts - _measured(
        five_volt_short_program(switch, RATED_27W), "awake"
    )


def _rests(switch: SwitchCorner) -> float:
    """The junction during a short that stays, as warm as its average heat makes it.

    The simulation shortens the wait of a sound switch, which so reads far too warm, and passes.
    """
    program = lasting_short_program(switch, RATED_27W, 0.1)
    return AMBIENT_C + KELVIN_PER_WATT * _measured(program, "watts")


def _rush(switch: SwitchCorner) -> float:
    """The peak current through the diode of the comparators while 20 V are plugged in."""
    program = plug_program(INPUT, switch, WRONG_SUPPLY_VOLTS, SHORT_CABLE_HENRY)
    ohms = switch.values[Ref.COMPARATOR_FEED]
    program.controls += [
        f"let rush = (v(vbus)-v(chips))/{ohms}",
        "meas tran result_rush max rush",
    ]
    return _measured(program, "rush")


@dataclass(frozen=True)
class Failure:
    """A simulation, its limit, and the switch without and with a broken part."""

    measure: Callable[[SwitchCorner], float]
    limit: float
    sound: SwitchCorner
    broken: SwitchCorner


# 1N4148W, Diodes DS30086 Rev. 32: non-repetitive peak forward current for 1 us (page 2).
DIODE_AMPS_MAX = 2.0
# Below it only the comparators and the rocker draw something.
LEFT_AMPS_MAX = 0.1
SAG_VOLTS_MAX = NOMINAL.volts - COMPARATOR_SUPPLY_VOLTS_MIN
FAILURES = {
    "R46 shorted": Failure(
        _plugged,
        PI_FLOOR_VOLTS,
        LATEST,
        LATEST.with_values({Ref.RAMP_SERIES: SHORTED_OHMS}),
    ),
    "D3 open": Failure(
        _loose, PI_FLOOR_VOLTS, LATEST, replace(LATEST, wait_diode=False)
    ),
    "R40 open": Failure(
        _runs_away, PI_VOLTS_ABSOLUTE_MAX, LATEST, LATEST.without(Ref.OVERVOLTAGE_DRIVE)
    ),
    "C162 open": Failure(
        _starts, WEAK_15W.amps, TYPICAL, TYPICAL.without(Ref.RAMP_CAPACITOR)
    ),
    "R47 shorted": Failure(
        _rush,
        DIODE_AMPS_MAX,
        TYPICAL,
        TYPICAL.with_values({Ref.COMPARATOR_FEED: SHORTED_OHMS}),
    ),
    "C160 open": Failure(
        _holds, LEFT_AMPS_MAX, TYPICAL, TYPICAL.without(Ref.COMPARATOR_SUPPLY)
    ),
    "D2 shorted": Failure(
        _sags, SAG_VOLTS_MAX, TYPICAL, replace(TYPICAL, held_by_diode=False)
    ),
    "C163 open": Failure(
        _rests, JUNCTION_C_MAX, TYPICAL, TYPICAL.without(Ref.LOW_SUPPLY_HOLD)
    ),
    "C161 open": Failure(
        _rests, JUNCTION_C_MAX, TYPICAL, TYPICAL.without(Ref.WAIT_CAPACITOR)
    ),
    "R44 open": Failure(
        _rests, JUNCTION_C_MAX, TYPICAL, TYPICAL.without(Ref.WAIT_DISCHARGE)
    ),
    "R41 shorted": Failure(
        _rests,
        JUNCTION_C_MAX,
        TYPICAL,
        TYPICAL.with_values({Ref.WAIT_DRIVE: SHORTED_OHMS}),
    ),
}


@pytest.mark.parametrize("failure", FAILURES.values(), ids=FAILURES)
def test_each_part_keeps_the_board_within_a_limit(failure: Failure) -> None:
    assert failure.measure(failure.sound) < failure.limit


@pytest.mark.parametrize("failure", FAILURES.values(), ids=FAILURES)
def test_without_it_the_board_leaves_the_limit(failure: Failure) -> None:
    assert failure.measure(failure.broken) > failure.limit
