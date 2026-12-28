"""A supply that is too high must not start the board, even for a moment.

The board stays off if the over-voltage pin of the eFuse wins the race against the enable
pin. The race is calculated for a live supply that is plugged in while the rocker is on. A
supply that rises slowly is another case: it starts the board first and trips it later.
"""

from dataclasses import replace

import pytest

from pcb.board.power.rocker import RockerNetwork
from pcb.board.power.spread import Spread
from pcb.board.power.usb_input import UsbInput
from pcb.board.power.wrong_supply import (
    WRONG_SUPPLY_VOLTS,
    enable_seconds,
    overvoltage_seconds,
)

USB = UsbInput.approved()
ROCKER = RockerNetwork.approved()

# From just above the highest trip voltage of 5.66 V, over the fixed voltages of USB Power
# Delivery.
WRONG_SUPPLIES = (5.7, 6.0, 9.0, 12.0, 15.0, WRONG_SUPPLY_VOLTS)


@pytest.mark.parametrize("supply_volts", WRONG_SUPPLIES)
def test_a_wrong_supply_never_starts_the_board(supply_volts: float) -> None:
    slowest_lock = overvoltage_seconds(USB, supply_volts).maximum
    assert slowest_lock < enable_seconds(ROCKER, supply_volts).minimum


@pytest.mark.parametrize("supply_volts", WRONG_SUPPLIES)
def test_a_hundred_times_the_filter_could_let_it_start(supply_volts: float) -> None:
    slow = replace(USB, overvoltage_filter=Spread.within(100e-9, 0.10))
    slowest_lock = overvoltage_seconds(slow, supply_volts).maximum
    assert slowest_lock > enable_seconds(ROCKER, supply_volts).minimum


def test_the_times_at_twenty_volts_are_those_of_a_calculation_by_hand() -> None:
    # 10.18 kohm with 1 nF from 4.33 V, and 15.91 kohm with 100 nF from 5.53 V, to 1.20 V.
    locked = overvoltage_seconds(USB, WRONG_SUPPLY_VOLTS).typical
    enabled = enable_seconds(ROCKER, WRONG_SUPPLY_VOLTS).typical
    assert (round(locked * 1e6, 1), round(enabled * 1e6)) == (3.3, 389)
