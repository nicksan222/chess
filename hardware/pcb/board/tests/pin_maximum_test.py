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
from shared.electronics import HallSensorPin
from shared.electronics.input_transistor import InputTransistorPin
from shared.electronics.pnp_transistor import PnpTransistorPin
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.shunt_reference import ShuntReferencePin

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
    # 20 V between gate and source, either way round, which the substitute stands (Vishay 62016
    # Rev. B, page 1). The approved part stands 25 V (Diodes DS35416 Rev. 12-2, page 2). The
    # drains count against the source, because the body diode would conduct above it.
    "DMP4015SSS-13": at_most(20, "1 2 3", above_pin="4")
    | at_most(20, "4", above_pin="1")
    | at_most(0, "5 6 7 8", above_pin="1"),
    # onsemi MMBT3906LT1/D, page 1: the base may stand 5 V above the emitter.
    "MMBT3906LT1G": at_most(5, "1", above_pin="2") | at_most(40, "2 3"),
    # TI SLCS005AH, section 5.1 (page 4). The substitutes stand 36 V.
    "LM393BIDR": at_most(36, "1 2 3 5 6 7 8") | at_most(GROUND_VOLTS, "4"),
    # onsemi TLV431A/D Rev. 28, "Maximum ratings".
    "TLV431BSN1T1G": at_most(18, "1 2") | at_most(GROUND_VOLTS, "3"),
    # Diodes DS30086 Rev. 32, "Maximum Ratings". The anode conducts before any limit.
    "1N4148W-7-F": at_most(100, "1", above_pin="2") | at_most(100, "2"),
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
    # Opsco SPC/SK9822 Rev 01, section 7 (page 4). The sheet of the ordered part, SK9822-001
    # B/1, has no number for the supply in its section 7 (page 5).
    "SK9822": at_most(5.5, "4")
    | at_most(0.3, "1 2 5 6", above_pin="4")
    | at_most(GROUND_VOLTS, "3"),
    # onsemi BSS138LT1/D, page 1. Ground stands for the lowest voltage of the source.
    "BSS138LT1G": at_most(20, "1") | at_most(50, "2 3"),
    # ProTek 05150.R16 (page 2), the breakdown, and MDD SMBJ20A (page 2), the stand-off voltage.
    # Above it, they may conduct.
    "SRV05-4-P-T7": at_most(6, "1 3 4 6") | at_most(GROUND_VOLTS, "2"),
    "SMBJ20A": at_most(20, "1") | at_most(GROUND_VOLTS, "2"),
}

# What the maker recommends for the supply and the inputs of a working chip.
RECOMMENDED: dict[str, Limits] = {
    # Section 5.2 (page 4). It asks for inputs 2 V below the supply, but note 1 on page 6 lets one
    # of the two go higher.
    "LM393BIDR": at_most(36, "2 3 5 6 8"),
    # "Recommended operating conditions".
    "TLV431BSN1T1G": at_most(16, "1 2"),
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
    "SK9822": at_most(5.3, "1 2 4"),
    # The stand-off voltage, page 2. No more than 5 uA pass up to there.
    "SRV05-4-P-T7": at_most(5, "1 3 4 6"),
}

# Parts whose ratings `part_ratings_test.py` and `contact_current_test.py` check, and pads.
NOT_A_CHIP = {"R", "C", "J", "F", "TP"}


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
        assert joined_pins(chip).keys() <= ABSOLUTE[code].keys(), chip.reference


def test_only_the_supply_of_the_leds_can_pass_its_absolute_maximum() -> None:
    # The known exception: the input switch may let up to 5.71 V through before it opens. See
    # "Open risk: a supply that is too high" in `docs/power.md`.
    found = highest_excesses(BOARD, ABSOLUTE, *STATES)
    assert found.keys() == {("SK9822", "4")}, found
    assert round(found["SK9822", "4"].volts, 2) == 5.71


def test_with_an_approved_supply_only_leds_and_clamp_leave_the_recommended_range() -> (
    None
):
    # The same open risk, at the top of the tolerance of the supply and without any loss
    # on the way to the LEDs. The clamp of the touch bus may then pass more than its 5 uA. The
    # pull-ups of 10 kohm in the screen feed it, and the Pi has its own ones.
    found = highest_excesses(BOARD, RECOMMENDED, HIGHEST_APPROVED)
    clamped = {("SRV05-4-P-T7", pin) for pin in "13"}
    assert found.keys() == {("SK9822", pin) for pin in "124"} | clamped, found
    assert round(found["SK9822", "4"].volts, 2) == 5.46


def test_a_wrong_supply_takes_no_pin_out_of_the_recommended_range() -> None:
    assert not highest_excesses(BOARD, RECOMMENDED, WRONG_SUPPLY)


def test_an_input_transistor_that_is_turned_round_is_found() -> None:
    board = Board()
    rewire(
        board.strip_parts[Ref.INPUT_SWITCH],
        {
            InputTransistorPin.SOURCE_1: BoardNet.FIVE_VOLTS,
            InputTransistorPin.SOURCE_2: BoardNet.FIVE_VOLTS,
            InputTransistorPin.SOURCE_3: BoardNet.FIVE_VOLTS,
            InputTransistorPin.DRAIN_5: BoardNet.VBUS,
        },
    )
    assert ("DMP4015SSS-13", "5") in highest_excesses(board, ABSOLUTE, WRONG_SUPPLY)


def test_a_sensor_on_the_five_volt_rail_is_found() -> None:
    board = Board()
    rewire(board.sensors["E4"], {HallSensorPin.SUPPLY: BoardNet.FIVE_VOLTS})
    found = highest_excesses(board, ABSOLUTE, *STATES)
    assert ("DRV5032FADBZR", "1") in found


def test_a_clamp_transistor_with_its_emitter_on_five_volts_is_found() -> None:
    board = Board()
    rewire(
        board.strip_parts[Ref.GATE_CLAMP],
        {PnpTransistorPin.EMITTER: BoardNet.FIVE_VOLTS},
    )
    assert ("MMBT3906LT1G", "1") in highest_excesses(board, ABSOLUTE, WRONG_SUPPLY)


def test_a_reference_without_its_feed_resistor_is_found() -> None:
    board = Board()
    rewire(
        board.strip_parts[Ref.INPUT_REFERENCE],
        {ShuntReferencePin.CATHODE: BoardNet.COMPARATOR_SUPPLY},
    )
    assert ("TLV431BSN1T1G", "2") in highest_excesses(board, ABSOLUTE, WRONG_SUPPLY)
