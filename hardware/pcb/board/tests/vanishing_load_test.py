"""The board must not switch itself off when its whole load vanishes at once.

The current that still flows in the cable lifts the input of the eFuse, and the over-voltage
pin can take that for a supply that is too high. Simulated in ngspice;
`power/running_board.py` lists what the model leaves out.
"""

from dataclasses import replace

import pytest

from pcb.board.power.efuse import RISING_THRESHOLD_VOLTS
from pcb.board.power.running_board import BulkCapacitor
from pcb.board.power.spread import Spread
from pcb.board.power.supply import CABLE_15W_OHMS, HIGH_AT_PLUG, SupplyCase
from pcb.board.power.supply_faults import (
    COLD_BULK,
    NEW_BULK,
    WORN_BULK,
    vanishing_load_program,
)
from pcb.board.power.usb_input import UsbInput
from pcb.board.power.usb_inrush import CABLES_HENRY
from pcb.harness.base.spice.render.program import run_program

INPUT = UsbInput.approved()
# 5 % high and at the highest point of its ripple.
HIGH = HIGH_AT_PLUG.ripple_crest
HIGH_BEHIND_CABLE = replace(HIGH, cable_ohms=CABLE_15W_OHMS)


def stays_on(
    usb: UsbInput, bulk: BulkCapacitor, case: SupplyCase, cable_henry: float
) -> None:
    program = vanishing_load_program(usb, bulk, case, cable_henry)
    trip_volts = RISING_THRESHOLD_VOLTS.minimum
    run_program(program.expect("overvoltage_pin", 1.0, trip_volts))


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
@pytest.mark.parametrize(
    "bulk", [NEW_BULK, COLD_BULK, WORN_BULK], ids=["new C1", "cold C1", "worn C1"]
)
def test_a_load_that_vanishes_does_not_trip_the_efuse(
    bulk: BulkCapacitor, cable_henry: float
) -> None:
    stays_on(INPUT, bulk, HIGH_BEHIND_CABLE, cable_henry)


def test_a_faster_filter_would_let_it_trip() -> None:
    faster = replace(INPUT, overvoltage_filter=Spread.within(220e-12, 0.1))
    with pytest.raises(ValueError, match="result_overvoltage_pin above"):
        stays_on(faster, COLD_BULK, HIGH_BEHIND_CABLE, max(CABLES_HENRY))


def test_a_high_supply_whose_cable_takes_nothing_off_can_trip_it() -> None:
    # Said in docs/power.md.
    with pytest.raises(ValueError, match="result_overvoltage_pin above"):
        stays_on(INPUT, NEW_BULK, HIGH, max(CABLES_HENRY))
