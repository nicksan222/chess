"""KiCad's electrical rules find nothing on the board that is not explained.

The rules compare the roles of the pins on each net: two outputs against each other, a
supply pin without a source, an input that nothing drives. They know no voltages and no
currents, so a clean report says nothing about either.
"""

from pathlib import Path

import pytest

from pcb.board.board import Board
from pcb.board.generate import ERC_ALLOWANCES, NAME, check_electrical_rules
from pcb.board.nets import UNUSED, BoardNet
from pcb.board.tests.reading import rewire
from pcb.harness.base.pcbnew.render.project import write_schematic_project
from pcb.harness.checks.pcbnew.reports import GENERATED_FOOTPRINTS
from shared.electronics.hall_sensor import HallSensorPin
from shared.electronics.input_transistor import InputTransistorPin
from shared.electronics.references import ComponentReference as Ref


def judge(board: Board, directory: Path) -> None:
    write_schematic_project(board, directory, NAME)
    check_electrical_rules(directory, directory / f"{NAME}.kicad_sch")


def test_the_board_has_no_unexplained_finding(tmp_path: Path) -> None:
    judge(Board(), tmp_path)


def test_no_finding_about_a_pin_is_allowed() -> None:
    # The one allowance concerns KiCad's footprint library, which this board does not use.
    assert ERC_ALLOWANCES == (GENERATED_FOOTPRINTS,)


@pytest.mark.parametrize("net", Board().power_flags)
def test_a_supply_without_a_source_is_found(net: BoardNet, tmp_path: Path) -> None:
    board = Board()
    board.power_flags = tuple(flag for flag in board.power_flags if flag is not net)
    with pytest.raises(ValueError, match=r"power_pin_not_driven"):
        judge(board, tmp_path)


def test_only_a_supply_whose_source_kicad_cannot_see_has_a_flag() -> None:
    # A flag tells KiCad to take a net for driven, so any other flag would hide a fault.
    assert set(Board().power_flags) == {
        # Through connectors.
        BoardNet.GROUND,
        BoardNet.VBUS,
        BoardNet.THREE_VOLTS_THREE,
        # Through a diode.
        BoardNet.COMPARATOR_SUPPLY,
    }


def test_an_input_switch_without_an_output_is_found(tmp_path: Path) -> None:
    board = Board()
    rewire(board.strip_parts[Ref.INPUT_SWITCH], {InputTransistorPin.DRAIN_5: UNUSED})
    with pytest.raises(ValueError, match=r"power_pin_not_driven.*U76 Pin 1 \[INPUT"):
        judge(board, tmp_path)


def test_two_sensors_on_one_line_are_found(tmp_path: Path) -> None:
    board = Board()
    output = HallSensorPin.ACTIVE_LOW_OUTPUT
    rewire(board.sensors["A2"], {output: board.sensors["A1"].net(output)})
    with pytest.raises(ValueError, match="pin_to_pin"):
        judge(board, tmp_path)
