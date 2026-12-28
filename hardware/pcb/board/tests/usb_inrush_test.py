"""Plugging in and starting must not overload the supply or trip the board's protection.

Simulated in ngspice; `power/usb_inrush.py` lists what the models leave out.
"""

from dataclasses import replace

import pytest

from pcb.board.power.efuse import (
    INPUT_FALL_VOLTS_PER_US_MAX,
    INPUT_RISE_VOLTS_PER_US_MAX,
    INPUT_VOLTS_MAX,
    RISING_THRESHOLD_VOLTS,
    startup_amps,
)
from pcb.board.power.spread import Spread, total
from pcb.board.power.supply import (
    HIGH_AT_PLUG,
    HIGHEST_AT_PLUG,
    NOMINAL,
    SupplyCase,
)
from pcb.board.power.usb_input import UsbInput
from pcb.board.power.usb_inrush import (
    CABLE_HENRY,
    CABLES_HENRY,
    FiveVoltRail,
    plug_program,
    start_program,
)
from pcb.harness.base.spice.render.program import run_program
from shared.components.power_supply import POWER_SUPPLY_RATED_AMPERES

USB = UsbInput.approved()
RAIL = FiveVoltRail.approved()
# USB Type-C R2.0: the most capacitance that a sink may put on VBUS when it is plugged in,
# and the current that a supply gives before it announces more.
SINK_FARADS_MAX = 10e-6
DEFAULT_USB_AMPS = 0.5


def fits_the_usb_limit(usb: UsbInput) -> bool:
    return usb.farads.maximum <= SINK_FARADS_MAX


def test_the_capacitance_on_vbus_is_within_the_usb_limit() -> None:
    assert fits_the_usb_limit(USB)
    another_ten = total(USB.large_farads, Spread.within(10e-6, 0.1))
    assert not fits_the_usb_limit(replace(USB, large_farads=another_ten))


def survives_the_ringing(usb: UsbInput, case: SupplyCase) -> None:
    run_program(
        plug_program(usb.quickest_trip(), case.volts)
        .expect("vbus", case.volts, INPUT_VOLTS_MAX)
        .expect("rise", 0, INPUT_RISE_VOLTS_PER_US_MAX)
        .expect("fall", 0, INPUT_FALL_VOLTS_PER_US_MAX)
    )


@pytest.mark.parametrize(
    "case",
    [NOMINAL, HIGHEST_AT_PLUG, HIGHEST_AT_PLUG.ripple_crest],
    ids=["nominal", "highest", "highest with ripple"],
)
def test_the_ringing_of_a_hot_plug_stays_within_the_ratings_of_the_efuse(
    case: SupplyCase,
) -> None:
    survives_the_ringing(USB, case)


def test_without_its_large_capacitor_the_input_would_fall_too_fast() -> None:
    small = replace(USB, large_farads=Spread.within(100e-9, 0.1))
    with pytest.raises(ValueError, match="result_fall above"):
        survives_the_ringing(small, NOMINAL)


def does_not_trip(usb: UsbInput, case: SupplyCase, cable_henry: float) -> None:
    program = plug_program(usb.quickest_trip(), case.volts, cable_henry)
    trip_volts = RISING_THRESHOLD_VOLTS.minimum
    run_program(program.expect("overvoltage_pin", 1.0, trip_volts))


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
def test_the_ringing_of_a_hot_plug_does_not_trip_the_efuse(cable_henry: float) -> None:
    does_not_trip(USB, HIGH_AT_PLUG.ripple_crest, cable_henry)


def test_without_its_filter_the_overvoltage_pin_would_trip() -> None:
    unfiltered = replace(USB, overvoltage_filter=Spread.exactly(10e-12))
    with pytest.raises(ValueError, match="result_overvoltage_pin above"):
        does_not_trip(unfiltered, NOMINAL, CABLE_HENRY)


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
