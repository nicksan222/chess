"""Every USB-C supply finds the board, and the CC contacts show which current it offers.

The windows are those of the USB Type-C specification, as an application note of ST repeats
them. A cable from USB-A has the resistor to 5 V inside, so it is among the cases.
"""

from dataclasses import dataclass

import pytest

from pcb.board.power.contract import resistance
from pcb.board.power.spread import Spread, worst_case
from shared.electronics.references import ComponentReference as Ref


@dataclass(frozen=True)
class Advertisement:
    """How a supply tells a device its current, and the voltage of the CC contact then.

    The maker of the supply chooses one of three ways: it feeds a current into the contact,
    or it has a resistor to 5 V or to 3.3 V.
    """

    amps: Spread
    ohms_to_five_volts: Spread
    ohms_to_three_volts: Spread
    lowest_volts: float
    highest_volts: float


# ST AN5225 revision 7, tables 5 and 7 (page 10), after the USB Type-C specification.
FIVE_VOLTS = Spread(4.75, 5.0, 5.5)
THREE_VOLTS = Spread.within(3.3, 0.05)
ADVERTISEMENTS = {
    "default": Advertisement(
        Spread.within(80e-6, 0.20),
        Spread.within(56e3, 0.20),
        Spread.within(36e3, 0.20),
        0.25,
        0.61,
    ),
    "1.5 A": Advertisement(
        Spread.within(180e-6, 0.08),
        Spread.within(22e3, 0.05),
        Spread.within(12e3, 0.05),
        0.70,
        1.16,
    ),
    "3.0 A": Advertisement(
        Spread.within(330e-6, 0.08),
        Spread.within(10e3, 0.05),
        Spread.within(4.7e3, 0.05),
        1.31,
        2.04,
    ),
}


def volts_outside(supply: Advertisement, pull_down: Spread) -> list[Spread]:
    """The voltages on the CC contact that do not tell this current."""

    def from_current(amps: float, ohms: float) -> float:
        return amps * ohms

    def from_resistor(volts: float, pull_up: float, ohms: float) -> float:
        return volts * ohms / (pull_up + ohms)

    results = (
        worst_case(from_current, supply.amps, pull_down),
        worst_case(from_resistor, FIVE_VOLTS, supply.ohms_to_five_volts, pull_down),
        worst_case(from_resistor, THREE_VOLTS, supply.ohms_to_three_volts, pull_down),
    )
    return [
        volts
        for volts in results
        if volts.minimum < supply.lowest_volts or volts.maximum > supply.highest_volts
    ]


@pytest.mark.parametrize("announced", ADVERTISEMENTS)
@pytest.mark.parametrize("contact", [Ref.CC1_PULL_DOWN, Ref.CC2_PULL_DOWN])
def test_every_usb_c_supply_recognises_the_board(contact: Ref, announced: str) -> None:
    assert not volts_outside(ADVERTISEMENTS[announced], resistance(contact))


@pytest.mark.parametrize("announced", ADVERTISEMENTS)
@pytest.mark.parametrize("wrong_ohms", [1e3, 10e3])
def test_another_resistor_would_not_be_recognised(
    announced: str, wrong_ohms: float
) -> None:
    pull_down = Spread.within(wrong_ohms, 0.01)
    assert volts_outside(ADVERTISEMENTS[announced], pull_down)
