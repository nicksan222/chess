"""Plugging in and starting must not overload the supply, nor open the input switch again.

Simulated in ngspice; `power/usb_inrush.py` lists what the models leave out.
"""

from dataclasses import replace

import pytest

from pcb.board.power.rocker import RockerNetwork, rocker_thresholds
from pcb.board.power.running_board import CABLES_HENRY
from pcb.board.power.spread import Spread, total
from pcb.board.power.supply import (
    HIGHEST_AT_PLUG,
    LOWEST_BEHIND_CABLE,
    NOMINAL,
    SupplyCase,
)
from pcb.board.power.supply_faults import PI_FLOOR_VOLTS, WEAK_15W
from pcb.board.power.switch_model import (
    HIGH_TRANSISTOR,
    LOW_TRANSISTOR,
    TYPICAL_TRANSISTOR,
    SwitchCorner,
    Transistor,
)
from pcb.board.power.usb_input import UsbInput
from pcb.board.power.usb_inrush import FiveVoltRail, plug_program, start_program
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.references import ComponentReference as Ref

USB = UsbInput.approved()
RAIL = FiveVoltRail.approved()
TYPICAL = SwitchCorner.typical()
# USB Type-C R2.0: the most capacitance that a sink may put on VBUS when it is plugged in.
SINK_FARADS_MAX = 10e-6
SUPPLIES = [LOWEST_BEHIND_CABLE, NOMINAL, HIGHEST_AT_PLUG]
SUPPLY_NAMES = ["lowest", "nominal", "highest"]


def fits_the_usb_limit(usb: UsbInput) -> bool:
    return usb.farads.maximum <= SINK_FARADS_MAX


def test_the_capacitance_on_vbus_is_within_the_usb_limit() -> None:
    assert fits_the_usb_limit(USB)
    another_ten = total(USB.farads, Spread.within(10e-6, 0.1))
    assert not fits_the_usb_limit(replace(USB, farads=another_ten))


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
def test_the_board_is_still_off_while_the_plug_rings(cable_henry: float) -> None:
    # So the ringing may well look like a supply that is too high: the wait starts anyway.
    volts = HIGHEST_AT_PLUG.ripple_crest.volts
    program = plug_program(
        USB.hardest_ringing(), TYPICAL.latest_trip(), volts, cable_henry
    )
    run_program(program.expect("five", 0, 0.5))


def starts_once(
    switch: SwitchCorner, case: SupplyCase, *, amps_max: float, lowest_volts: float
) -> None:
    """Without asking the supply for more, and with +5V up to the end."""
    program = start_program(RAIL, switch, case, WEAK_15W.amps)
    program.expect("amps", 0, amps_max).expect("lowest", lowest_volts, case.volts)
    program.expect("five", 0.95 * case.volts, case.volts)
    run_program(program.expect("seconds", 0.2, 1.0).expect("restarts", 0, 1e-6))


@pytest.mark.parametrize("case", SUPPLIES, ids=SUPPLY_NAMES)
@pytest.mark.parametrize(
    "transistor",
    [TYPICAL_TRANSISTOR, HIGH_TRANSISTOR],
    ids=["typical", "high threshold"],
)
def test_the_board_starts_without_reaching_the_limit_of_the_weakest_supply(
    transistor: Transistor, case: SupplyCase
) -> None:
    switch = replace(TYPICAL, transistor=transistor)
    starts_once(
        switch, case, amps_max=0.98 * WEAK_15W.amps, lowest_volts=PI_FLOOR_VOLTS
    )


@pytest.mark.parametrize("case", SUPPLIES, ids=SUPPLY_NAMES)
def test_a_transistor_that_conducts_early_starts_the_board_once_too(
    case: SupplyCase,
) -> None:
    # The supply then may reach its limit for some milliseconds, and its voltage sinks. It stays
    # far above the voltage at which the low-supply comparator opens the switch.
    switch = replace(TYPICAL, transistor=LOW_TRANSISTOR)
    lowest = rocker_thresholds(RockerNetwork.approved()).falling.maximum + 0.3
    starts_once(switch, case, amps_max=1.5 * WEAK_15W.amps, lowest_volts=lowest)


# What docs/bring-up.md lets the builder look for on an oscilloscope: +5V rises in one go, and not
# too fast. The least lies between the 1.4 ms of the quickest transistor, with a C162 at the low end
# of its tolerance, and the 1.1 ms of the slowest one without C162.
RISE_SECONDS_MIN, RISE_SECONDS_MAX = 1.3e-3, 5e-3


def rises_slowly_on_the_bench(switch: SwitchCorner) -> None:
    program = start_program(RAIL, switch, NOMINAL, WEAK_15W.amps, with_pi=False)
    run_program(program.expect("rise", RISE_SECONDS_MIN, RISE_SECONDS_MAX))


@pytest.mark.parametrize(
    "transistor",
    [LOW_TRANSISTOR, TYPICAL_TRANSISTOR, HIGH_TRANSISTOR],
    ids=["low threshold", "typical", "high threshold"],
)
def test_the_bench_can_tell_a_board_without_its_ramp(transistor: Transistor) -> None:
    switch = replace(TYPICAL, transistor=transistor)
    rises_slowly_on_the_bench(switch)
    with pytest.raises(ValueError, match="result_rise (below|above)"):
        rises_slowly_on_the_bench(switch.without(Ref.RAMP_CAPACITOR))


def test_without_the_ramp_the_start_would_overload_the_supply() -> None:
    bare = TYPICAL.without(Ref.RAMP_CAPACITOR)
    with pytest.raises(ValueError, match="result_amps above"):
        starts_once(
            bare, NOMINAL, amps_max=1.5 * WEAK_15W.amps, lowest_volts=PI_FLOOR_VOLTS
        )
