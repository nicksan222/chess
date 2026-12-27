"""The rocker must switch the board on at any normal supply, once per movement.

The thresholds are calculated from the limits of TI SLVSFC9C and are those of section 3
of the hardware data sheet. The contact movements run in ngspice with typical parts. The
maker of the rocker states no bounce time, so the chatter and the knock are assumptions.
"""

from dataclasses import replace
from itertools import accumulate, repeat

import pytest

from pcb.board.power.efuse import PIN_VOLTS_ABSOLUTE_MAX, SupplyThresholds
from pcb.board.power.rocker import (
    SIMULATED_SECONDS,
    RockerNetwork,
    contact_program,
    enable_pin_volts,
    rocker_thresholds,
)
from pcb.board.power.spread import Spread
from pcb.board.power.supply import (
    LOWEST_BEHIND_CABLE,
    PI_3B_PEAK_AMPS,
    rail_voltages,
)
from pcb.harness.base.spice.render.program import run_program
from shared.components.chips import RESISTOR_0603, RESISTOR_1206
from shared.components.power_supply import POWER_SUPPLY_OUTPUT_VOLTS
from shared.dimensions import STRIP_PLACEMENTS
from shared.electronics.references import ComponentReference
from shared.electronics.sk9822 import LED_FRAME_AMPS_MAX

APPROVED = RockerNetwork.approved()
# Assumed: a jolt opens the closed contact for this long.
KNOCK_SECONDS = 0.2e-3
# The highest fixed voltage that a USB-C supply can put on the plug by mistake.
WRONG_SUPPLY_VOLTS = 20.0
# The most that USB allows on VBUS of a supply that was not asked for more than 5 V.
USB_VOLTS_MAX = 5.5
# What the maker's sheet of the Yageo RC resistors allows up to 70 C.
RATED_WATTS = {RESISTOR_0603.package: 0.1, RESISTOR_1206.package: 0.25}
WATTS_OF_AN_0805 = 0.125

CLOSED_AT = 1e-3
RUNNING_AT = 20e-3
# Assumed: 5 ms of chatter, open and closed for 0.25 ms each, ending closed.
CHATTER = tuple(accumulate(repeat(0.25e-3, 20), initial=CLOSED_AT))
STEADY_AT = CHATTER[-1]


def test_the_thresholds_are_those_of_the_data_sheet() -> None:
    limits = rocker_thresholds(APPROVED)
    assert (round(limits.rising.minimum, 2), round(limits.rising.maximum, 2)) == (
        4.20,
        4.51,
    )
    assert (round(limits.falling.minimum, 2), round(limits.falling.maximum, 2)) == (
        3.82,
        4.11,
    )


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


def survives_a_wrong_supply(network: RockerNetwork) -> bool:
    volts = enable_pin_volts(network, WRONG_SUPPLY_VOLTS)
    return volts.maximum < PIN_VOLTS_ABSOLUTE_MAX


def test_twenty_volts_on_the_plug_do_not_destroy_the_enable_pin() -> None:
    assert survives_a_wrong_supply(APPROVED)
    lower_divider = replace(APPROVED, top=Spread.within(33e3, 0.01))
    assert not survives_a_wrong_supply(lower_divider)


def survives_a_grounded_lead(series: Spread, rated_watts: float) -> bool:
    """A pinched lead that touches ground puts the whole supply on this resistor."""
    return USB_VOLTS_MAX**2 / series.minimum < rated_watts


def test_a_grounded_rocker_lead_does_not_overload_the_series_resistor() -> None:
    placed = STRIP_PLACEMENTS[ComponentReference.ROCKER_SERIES].part
    assert placed is not None
    assert survives_a_grounded_lead(APPROVED.series, RATED_WATTS[placed.package])
    assert not survives_a_grounded_lead(APPROVED.series, WATTS_OF_AN_0805)


def test_the_board_starts_once_through_a_chattering_contact() -> None:
    run_program(
        contact_program(APPROVED, CHATTER, POWER_SUPPLY_OUTPUT_VOLTS)
        .expect("on", STEADY_AT, STEADY_AT + 5e-3)
        .expect("restarts", 0, 1e-6)
    )


KNOCK = (CLOSED_AT, RUNNING_AT, RUNNING_AT + KNOCK_SECONDS)


def test_a_short_loss_of_contact_does_not_restart_the_board() -> None:
    run_program(
        contact_program(APPROVED, KNOCK, POWER_SUPPLY_OUTPUT_VOLTS).expect(
            "restarts", 0, 1e-6
        )
    )


@pytest.mark.parametrize("moves", [CHATTER, KNOCK])
def test_without_the_filter_the_board_starts_more_than_once(
    moves: tuple[float, ...],
) -> None:
    unfiltered = replace(APPROVED, filter_capacitor=Spread.exactly(100e-12))
    program = contact_program(unfiltered, moves, POWER_SUPPLY_OUTPUT_VOLTS)
    with pytest.raises(ValueError, match="ASSERTION FAILED: result_restarts above"):
        run_program(program.expect("restarts", 0, 1e-6))


def test_opening_the_rocker_turns_the_board_off_for_good() -> None:
    program = contact_program(
        APPROVED, (CLOSED_AT, RUNNING_AT), POWER_SUPPLY_OUTPUT_VOLTS
    )
    program.controls += [
        "meas tran result_off when v(enabled)=0.5 fall=last",
        f"meas tran result_at_the_end find v(enabled) at={SIMULATED_SECONDS * 0.99}",
    ]
    run_program(
        program.expect("off", RUNNING_AT, RUNNING_AT + 2e-3).expect(
            "at_the_end", 0, 0.01
        )
    )
