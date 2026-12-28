"""A supply whose voltage runs away must be cut off before +5V destroys the Pi.

Simulated in ngspice from a slow climb to a step, because the filter of the over-voltage pin
lets the voltage run on for a moment. `power/running_board.py` lists what the model leaves out.
"""

from dataclasses import replace

import pytest

from pcb.board.power.spread import Spread
from pcb.board.power.supply_faults import (
    CHIP_VOLTS_ABSOLUTE_MAX,
    FASTER_CLIMBS,
    NEW_BULK,
    PI_VOLTS_ABSOLUTE_MAX,
    USB_CLIMBS,
    WORN_AND_COLD_BULK,
    highest_runaway_volts,
)
from pcb.board.power.usb_input import UsbInput
from pcb.board.power.usb_inrush import CABLES_HENRY
from shared.electronics.sk9822 import SUPPLY_ABSOLUTE_MAX_VOLTS

INPUT = UsbInput.approved()


@pytest.mark.parametrize("cable_henry", CABLES_HENRY)
def test_the_efuse_opens_before_five_volts_gets_too_high_for_the_pi(
    cable_henry: float,
) -> None:
    # A new C1, and one that is only worn or only cold, hold +5V lower than this one.
    highest = highest_runaway_volts(
        INPUT, WORN_AND_COLD_BULK, USB_CLIMBS, cable_henry=cable_henry
    )
    assert highest < PI_VOLTS_ABSOLUTE_MAX


def test_a_slower_filter_on_the_overvoltage_pin_is_noticed() -> None:
    # The hot plug needs a filter that is slow enough, a runaway supply one that is fast enough.
    slower = replace(INPUT, overvoltage_filter=Spread.within(10e-9, 0.1))
    highest = highest_runaway_volts(slower, NEW_BULK, USB_CLIMBS)
    assert highest > PI_VOLTS_ABSOLUTE_MAX


def test_a_supply_that_jumps_is_too_fast_for_the_pi_but_not_for_the_chips() -> None:
    # Said in docs/power.md. No USB supply may change its voltage so fast.
    highest = highest_runaway_volts(INPUT, WORN_AND_COLD_BULK, FASTER_CLIMBS)
    assert PI_VOLTS_ABSOLUTE_MAX < highest < CHIP_VOLTS_ABSOLUTE_MAX


def test_lit_leds_are_not_protected_from_a_runaway_supply() -> None:
    # The open risk in docs/power.md: the eFuse trips later than the LEDs need.
    highest = highest_runaway_volts(INPUT, NEW_BULK, USB_CLIMBS, leds_on=True)
    assert highest > SUPPLY_ABSOLUTE_MAX_VOLTS
