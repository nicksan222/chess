"""The circuit, its parts and its placement only change on purpose.

`golden_board/` holds the approved board as text. A difference is either a mistake or a
change that belongs in review: `golden.py` says how to record it.
"""

import subprocess
import sys
from difflib import unified_diff
from pathlib import Path

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.golden import (
    DRILLS,
    RECORDS,
    drills,
    record,
    texts,
    write_routed,
)
from pcb.components.resistors.resistor_33_ohm import Resistor33Ohm
from pcb.components.resistors.resistor_56_ohm import Resistor56Ohm
from pcb.harness import BoardOutline, Circuit, Placement, Point, Side
from pcb.harness.base.pcbnew.layout import BoardLayout, MountingHole

CENTRE = Placement(0, 0)


@pytest.mark.parametrize("name", texts(Board()))
def test_the_board_is_the_recorded_one(name: str) -> None:
    difference = unified_diff(
        (RECORDS / name).read_text().splitlines(),
        texts(Board())[name].splitlines(),
        "recorded",
        "declared",
        lineterm="",
        n=0,
    )
    assert not list(difference), (
        "if this change is on purpose, record it as golden.py says"
    )


def test_recording_writes_what_the_comparison_reads(tmp_path: Path) -> None:
    board = Board()
    record(board, tmp_path)
    written = {path.name: path.read_text() for path in tmp_path.iterdir()}
    assert written == texts(board)
    assert written.keys() | {DRILLS} == {path.name for path in RECORDS.iterdir()}


def test_the_routed_board_has_the_recorded_holes(routed_file: Path) -> None:
    assert drills(routed_file) == (RECORDS / DRILLS).read_text()


def test_another_hole_shows_in_the_drill_record(tmp_path: Path) -> None:
    def record_of(*sizes_mm: float) -> str:
        circuit = Circuit(BoardNet, outline=BoardOutline(20, 20))
        circuit.layout = BoardLayout(
            copper_layers=2,
            holes=tuple(
                MountingHole(f"H{number}", Point(5 * number - 7.5, 0), size)
                for number, size in enumerate(sizes_mm)
            ),
        )
        return drills(write_routed(circuit, tmp_path / str(sizes_mm)))

    assert record_of(3.0) == "1 x unplated 3 mm\n"
    assert record_of(3.0, 3.0) == "2 x unplated 3 mm\n"
    assert record_of(3.0, 3.2) == "1 x unplated 3 mm\n1 x unplated 3.2 mm\n"


def series_resistor(
    constructor: type[Resistor33Ohm | Resistor56Ohm] = Resistor56Ohm,
    placement: Placement = CENTRE,
    line: BoardNet = BoardNet.LCD_SCLK_R,
    reference: str = "R26",
) -> dict[str, str]:
    circuit = Circuit(BoardNet)
    circuit.place(
        constructor,
        reference=reference,
        placement=placement,
        purpose="Series resistor",
        terminal_a=BoardNet.LCD_SCLK,
        terminal_b=line,
    )
    return texts(circuit)


@pytest.mark.parametrize(
    ("changed", "files"),
    [
        (series_resistor(line=BoardNet.LCD_MOSI_R), {"netlist.txt"}),
        (series_resistor(Resistor33Ohm), {"netlist.txt", "parts.txt"}),
        (series_resistor(placement=Placement(0.001, 0)), {"placement.txt"}),
        (series_resistor(placement=Placement(0, 0, 180)), {"placement.txt"}),
        (
            series_resistor(placement=Placement(0, 0, side=Side.BOTTOM)),
            {"placement.txt"},
        ),
        (
            series_resistor(reference="R27"),
            {"netlist.txt", "parts.txt", "placement.txt"},
        ),
    ],
    ids=["connection", "value", "place", "rotation", "side", "reference"],
)
def test_every_kind_of_change_shows_in_its_file(
    changed: dict[str, str], files: set[str]
) -> None:
    before = series_resistor()
    assert {name for name in before if before[name] != changed[name]} == files


def test_a_place_does_not_change_below_the_resolution_of_an_assembly_machine() -> None:
    assert series_resistor(placement=Placement(-0.0, 0.0000004)) == series_resistor()


def test_boards_do_not_share_parts() -> None:
    first, second = Board(), Board()
    assert first.sensors["A1"] is not second.sensors["A1"]
    first.leds.clear()
    assert len(second.leds) == 64


def test_declaring_a_board_needs_no_kicad_and_writes_no_file(tmp_path: Path) -> None:
    declare = (
        "import sys; from pcb.board.board import Board; Board(); "
        "sys.exit('pcbnew' in sys.modules)"
    )
    hardware = Path(__file__).resolve().parents[3]
    subprocess.run(
        (sys.executable, "-c", declare),
        cwd=tmp_path,
        env={"PYTHONPATH": str(hardware)},
        check=True,
    )
    assert not tuple(tmp_path.iterdir())
