"""No pin of a chip sees more than the maker of the chip allows, in any state.

The limits are typed from the makers' sheets, by ordering code and pin number. The voltages
are steady ones: the peak while a live cable is plugged in is not among them.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from string import digits

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.board_states import (
    HIGHEST_APPROVED,
    STATES,
    WRONG_SUPPLY,
    BoardState,
    joined_pins,
    state_volts,
)
from pcb.board.tests.reading import placed_parts, rewire
from pcb.harness import BoardComponent
from pcb.harness.components.resistor import ResistorPin
from shared.electronics import HallSensorPin
from shared.electronics.references import ComponentReference as Ref

BOARD = Board()


@dataclass(frozen=True)
class Limit:
    """The highest volts of a pin above ground, or above the pin that is named here."""

    volts: float
    above_pin: str = ""


type Limits = dict[str, Limit]


def at_most(volts: float, pins: str, above_pin: str = "") -> Limits:
    return {pin: Limit(volts, above_pin) for pin in pins.split()}


GROUND_VOLTS = 0.0

# What destroys the part. Every joined pin has an entry.
ABSOLUTE: dict[str, Limits] = {
    # TI SLVSFC9C, section 6.1 (page 7).
    "TPS259470ARPWR": at_most(6.5, "1 2 4")
    | at_most(28, "5 6")
    | at_most(GROUND_VOLTS, "8"),
    # TI SLVS841G, section 6.1 (page 5).
    "TPS2553DBVR": at_most(7, "1 3 4 5 6") | at_most(GROUND_VOLTS, "2"),
    # TI SCLS264R, section 5.1 (page 5): an output may stand 0.5 V above the supply.
    "SN74AHCT125DR": at_most(7, "1 2 4 5 9 10 12 13 14")
    | at_most(0.5, "3 6", above_pin="14")
    | at_most(GROUND_VOLTS, "7"),
    # TI SCPS233E, section 6.1 (page 5).
    "TCA9554PWR": at_most(6, "1 2 3 4 5 6 7 9 10 11 12 14 15 16")
    | at_most(GROUND_VOLTS, "8"),
    # TI SLVSDC7H, section 6.1 (page 4).
    "DRV5032FADBZR": at_most(5.5, "1")
    | at_most(0.3, "2", above_pin="1")
    | at_most(GROUND_VOLTS, "3"),
    # Opsco SK9822-A-000 B/0, section 7 (page 5), gives the signals. It has no number for
    # the supply: 5.5 V is from SPC/SK9822-A Rev 01, an older sheet of the same LED.
    "SK9822-A": at_most(5.5, "4")
    | at_most(0.3, "1 2 5 6", above_pin="4")
    | at_most(GROUND_VOLTS, "3"),
    # ProTek 05150.R16 (page 2) and MDD SMBJ20A (page 2). Above it, they may conduct.
    "SRV05-4-P-T7": at_most(5, "1 3 4 5 6") | at_most(GROUND_VOLTS, "2"),
    "SMBJ20A": at_most(20, "1") | at_most(GROUND_VOLTS, "2"),
}
# These have no number. The sheet of the eFuse calls them "internally limited".
SET_BY_THE_CHIP = {"TPS259470ARPWR": {"7", "9", "10"}}

# What the maker recommends for the supply and the inputs of a working chip.
RECOMMENDED: dict[str, Limits] = {
    # Section 6.3 (page 8).
    "TPS259470ARPWR": at_most(5, "1 4") | at_most(1.5, "2") | at_most(23, "5"),
    # Section 6.3 (page 5).
    "TPS2553DBVR": at_most(6.5, "1 3"),
    # Section 5.2 (page 5).
    "SN74AHCT125DR": at_most(5.5, "1 2 4 5 9 10 12 13 14"),
    # Section 6.3 (page 5).
    "TCA9554PWR": at_most(5.5, "1 2 3 4 5 6 7 9 10 11 12 16")
    | at_most(0, "14 15", above_pin="16"),
    # Section 6.3 (page 4).
    "DRV5032FADBZR": at_most(5.5, "1"),
    # Section 9 (page 6).
    "SK9822-A": at_most(5.3, "1 2 4"),
}

# Parts whose ratings `part_ratings_test.py` and `contact_current_test.py` check, and pads.
NOT_A_CHIP = {"R", "C", "J", "TP"}


@dataclass(frozen=True)
class Excess:
    """One pin above its limit."""

    pin: str
    state: str
    volts: float
    allowed: float


def chips(board: Board) -> list[BoardComponent[StrEnum]]:
    return [
        part
        for part in placed_parts(board)
        if part.reference.rstrip(digits) not in NOT_A_CHIP
    ]


def highest_excesses(
    board: Board, table: Mapping[str, Limits], *states: BoardState
) -> dict[tuple[str, str], Excess]:
    """The worst pin beyond each entry of the table, by ordering code and pin number."""
    pins = [
        (chip, joined_pins(chip), pin, limit)
        for chip in chips(board)
        for pin, limit in table.get(chip.definition.product.part_number, {}).items()
    ]
    found: dict[tuple[str, str], Excess] = {}
    for state in states:
        for volts in state_volts(board, state):
            for chip, nets, pin, limit in pins:
                if pin not in nets:
                    continue
                seen, allowed = volts[nets[pin]], limit.volts
                if limit.above_pin:
                    allowed += volts[nets[limit.above_pin]]
                entry = chip.definition.product.part_number, pin
                if seen > max(allowed, found[entry].volts if entry in found else 0.0):
                    name = f"{chip.reference}.{pin}"
                    found[entry] = Excess(name, state.name, seen, allowed)
    return found


def test_every_joined_pin_of_every_chip_has_a_limit() -> None:
    for chip in chips(BOARD):
        code = chip.definition.product.part_number
        limited = ABSOLUTE[code].keys() | SET_BY_THE_CHIP.get(code, set())
        assert joined_pins(chip).keys() <= limited, chip.reference


def test_only_the_supply_of_the_leds_can_pass_its_absolute_maximum() -> None:
    # The known exception: the eFuse may let up to 5.66 V through before it trips. See
    # "Open risk: a supply that is too high" in `docs/power.md`.
    found = highest_excesses(BOARD, ABSOLUTE, *STATES)
    assert found.keys() == {("SK9822-A", "4")}, found
    assert round(found["SK9822-A", "4"].volts, 2) == 5.66


def test_with_an_approved_supply_only_the_leds_leave_the_recommended_range() -> None:
    # The same open risk, at the top of the tolerance of the supply and without any loss
    # on the way to the LEDs.
    found = highest_excesses(BOARD, RECOMMENDED, HIGHEST_APPROVED)
    assert found.keys() == {("SK9822-A", pin) for pin in "124"}, found
    assert round(found["SK9822-A", "4"].volts, 2) == 5.46


def test_a_wrong_supply_takes_only_two_pins_out_of_the_recommended_range() -> None:
    # Both belong to the eFuse, which is off then. They stay below their 6.5 V.
    found = highest_excesses(BOARD, RECOMMENDED, WRONG_SUPPLY)
    assert {
        code_and_pin: round(pin.volts, 2) for code_and_pin, pin in found.items()
    } == {
        ("TPS259470ARPWR", "1"): 5.53,
        ("TPS259470ARPWR", "2"): 4.33,
    }


def test_the_fault_pull_up_on_the_input_is_found() -> None:
    board = Board()
    pull_up = board.strip_parts[Ref.EFUSE_FAULT_PULL_UP]
    rewire(pull_up, {ResistorPin.TERMINAL_A: BoardNet.VBUS})
    assert ("TPS259470ARPWR", "4") in highest_excesses(board, ABSOLUTE, WRONG_SUPPLY)


def test_a_sensor_on_the_five_volt_rail_is_found() -> None:
    board = Board()
    rewire(board.sensors["E4"], {HallSensorPin.SUPPLY: BoardNet.FIVE_VOLTS})
    found = highest_excesses(board, ABSOLUTE, *STATES)
    assert ("DRV5032FADBZR", "1") in found


def test_an_enable_pin_without_its_lower_resistor_is_found() -> None:
    board = Board()
    rewire(
        board.strip_parts[Ref.EFUSE_ENABLE_BOTTOM],
        {ResistorPin.TERMINAL_A: BoardNet.GROUND},
    )
    assert ("TPS259470ARPWR", "1") in highest_excesses(board, ABSOLUTE, WRONG_SUPPLY)
