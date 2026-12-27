"""Plugging in and starting must not overload the supply or trip the board's protection.

Simulated in ngspice; `power/usb_inrush.py` lists what the models leave out.
"""

from dataclasses import replace

import pytest

from pcb.board.power.efuse import (
    INPUT_VOLTS_MAX,
    RISING_THRESHOLD_VOLTS,
    startup_amps,
)
from pcb.board.power.spread import Spread, total
from pcb.board.power.supply import NOMINAL
from pcb.board.power.usb_inrush import (
    FiveVoltRail,
    UsbInput,
    plug_program,
    start_program,
)
from pcb.harness.base.spice.render.program import run_program
from shared.components.power_supply import (
    POWER_SUPPLY_OUTPUT_VOLTS,
    POWER_SUPPLY_RATED_AMPERES,
)

USB = UsbInput.approved()
RAIL = FiveVoltRail.approved()
# USB Type-C R2.0: the most capacitance that a sink may put on VBUS when it is plugged in,
# and the current that a supply gives before it announces more.
SINK_FARADS_MAX = 10e-6
DEFAULT_USB_AMPS = 0.5


def fits_the_usb_limit(usb: UsbInput) -> bool:
    return usb.input_farads.maximum <= SINK_FARADS_MAX


def test_the_capacitance_on_vbus_is_within_the_usb_limit() -> None:
    assert fits_the_usb_limit(USB)
    another_ten = total(USB.input_farads, Spread.within(10e-6, 0.1))
    assert not fits_the_usb_limit(replace(USB, input_farads=another_ten))


@pytest.mark.parametrize("share", [1.0, 1.05], ids=["nominal", "5 % high"])
def test_the_ringing_of_a_hot_plug_does_no_harm(share: float) -> None:
    # An undamped cable at most doubles the step. More than 1.5 times shows that it rings.
    volts = POWER_SUPPLY_OUTPUT_VOLTS * share
    run_program(
        plug_program(USB, volts)
        .expect("vbus", 1.5 * volts, INPUT_VOLTS_MAX)
        .expect("overvoltage_pin", 1.0, RISING_THRESHOLD_VOLTS.minimum)
    )


def test_without_its_filter_the_overvoltage_pin_would_trip() -> None:
    unfiltered = replace(USB, overvoltage_filter=Spread.exactly(10e-12))
    program = plug_program(unfiltered, POWER_SUPPLY_OUTPUT_VOLTS)
    program.expect("overvoltage_pin", 1.0, RISING_THRESHOLD_VOLTS.minimum)
    with pytest.raises(ValueError, match="result_overvoltage_pin above"):
        run_program(program)


def start(rail: FiveVoltRail) -> dict[str, float]:
    """Any USB supply must be able to start the board, before it announces its current."""
    program = start_program(rail, NOMINAL).expect("amps", 0, DEFAULT_USB_AMPS)
    return run_program(program.expect("seconds", 0, 0.1))


def test_the_board_starts_within_the_default_usb_current() -> None:
    farads = total(RAIL.bulk_farads, RAIL.ceramic_farads)
    calculated = startup_amps(RAIL.slew_volts_per_second, farads).maximum
    assert abs(start(RAIL)["result_amps"] - calculated) < 0.03 * calculated


def test_without_its_slew_capacitor_the_start_would_overload_the_supply() -> None:
    # SLVSFC9C 6.7: 12 V/ms at the least with an open dVdt pin.
    open_pin = replace(RAIL, slew_volts_per_second=Spread.exactly(12.14e3))
    with pytest.raises(ValueError, match="result_amps above"):
        start(open_pin)


def test_the_restart_after_an_overvoltage_stays_within_the_supply_rating() -> None:
    # The eFuse skips the slow start then (SLVSFC9C 7.3.3): only its limit holds.
    assert RAIL.limit_amps.maximum < POWER_SUPPLY_RATED_AMPERES
