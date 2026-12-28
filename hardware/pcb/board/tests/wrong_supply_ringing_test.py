"""A live source of 9 to 20 V that is plugged in must not destroy the eFuse.

A USB-C charger that follows the standard starts at 5 V. These are sources that do not: an
adapter with a round plug, or a faulty charger. The eFuse stays open for them, so the danger is
the ringing at the moment of plugging in. It is simulated and has not been measured.
"""

from dataclasses import replace

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.efuse import (
    INPUT_FALL_VOLTS_PER_US_MAX,
    INPUT_RISE_VOLTS_PER_US_MAX,
    INPUT_VOLTS_ABSOLUTE_MAX,
    PIN_VOLTS_ABSOLUTE_MAX,
    overvoltage_window,
)
from pcb.board.power.usb_input import InputCorner, UsbInput
from pcb.board.power.usb_inrush import CABLE_HENRY, CABLES_HENRY, plug_program
from pcb.board.power.wrong_supply import WRONG_SUPPLY_VOLTS
from pcb.harness.base.spice.render.program import run_program
from shared.electronics.references import ComponentReference as Ref

INPUT = UsbInput.approved().quickest_trip()
# The fixed voltages of USB Power Delivery above 5 V, the highest one also 5 % high.
SOURCES = (9.0, 12.0, 15.0, WRONG_SUPPLY_VOLTS, 1.05 * WRONG_SUPPLY_VOLTS)


def broken_ratings(
    usb: InputCorner, volts: float, cable_henry: float = CABLE_HENRY
) -> set[str]:
    """The absolute maximum ratings of the eFuse that the ringing leaves."""
    limits = {
        "vbus": INPUT_VOLTS_ABSOLUTE_MAX,
        "rise": INPUT_RISE_VOLTS_PER_US_MAX,
        "fall": INPUT_FALL_VOLTS_PER_US_MAX,
        "overvoltage_pin": PIN_VOLTS_ABSOLUTE_MAX,
    }
    program = plug_program(usb, volts, cable_henry)
    for name in limits:
        program.expect(name, 0, 1000)
    results = run_program(program)
    return {name for name, limit in limits.items() if results[f"result_{name}"] > limit}


def test_the_efuse_stays_open_for_every_wrong_source() -> None:
    window = overvoltage_window(
        resistance(Ref.EFUSE_OVERVOLTAGE_TOP), resistance(Ref.EFUSE_OVERVOLTAGE_BOTTOM)
    )
    assert window.rising.maximum < min(SOURCES)


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
def test_no_wrong_source_takes_the_efuse_out_of_its_ratings(cable_henry: float) -> None:
    for volts in SOURCES:
        assert broken_ratings(INPUT, volts, cable_henry) == set()


@pytest.mark.parametrize(
    ("volts", "broken"),
    [
        (9.0, {"fall"}),
        (12.0, {"vbus", "fall"}),
        (15.0, {"vbus"}),
        (WRONG_SUPPLY_VOLTS, {"vbus"}),
        (1.05 * WRONG_SUPPLY_VOLTS, {"vbus"}),
    ],
)
def test_without_the_damping_resistor_every_source_breaks_a_rating(
    volts: float, broken: set[str]
) -> None:
    assert broken_ratings(replace(INPUT, damping_ohms=1e-3), volts) == broken


def test_a_very_short_cable_breaks_both_speed_limits_at_twenty_volts() -> None:
    assert broken_ratings(INPUT, WRONG_SUPPLY_VOLTS, 0.1e-6) == {"rise", "fall"}


def test_without_the_surge_clamp_the_highest_source_breaks_a_rating() -> None:
    unclamped = replace(INPUT, clamp_volts=1000.0)
    assert broken_ratings(unclamped, max(SOURCES)) == {"vbus"}
