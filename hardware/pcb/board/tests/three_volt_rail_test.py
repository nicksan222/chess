"""The 3.3 V pins of the Pi feed the screen, the sensors and the expanders.

The sums come from the largest currents in the makers' sheets; that of the screen is an
estimate. They are compared with what the board plans to take. No document of Raspberry Pi
says what the pins may give, so only a measurement can show that the rail holds.
"""

from dataclasses import dataclass

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.power.supply import DISPLAY_AMPS, SENSOR_AMPS
from pcb.board.tests.board_states import (
    THREE_VOLT_BUDGET_AMPS,
    THREE_VOLTS_MAX,
    joined_pins,
)
from pcb.board.tests.reading import placed_parts, rewire
from pcb.harness.components.resistor import Resistor, ResistorPin
from shared.electronics.references import ComponentReference as Ref

BOARD = Board()


@dataclass(frozen=True)
class Load:
    """The largest current of a part in amperes: on average, and while a sensor samples."""

    average: float
    sampling: float

    def __add__(self, other: "Load") -> "Load":
        return Load(self.average + other.average, self.sampling + other.sampling)


NOTHING = Load(0, 0)

# By ordering code.
LOADS = {
    # TI SLVSDC7H, section 6.5: ICC(AVG) of the FA version and ICC(PK). A sensor is awake
    # for 40 us at a time, and for up to 100 us when its supply appears.
    "DRV5032FADBZR": Load(3.5e-6, 2.7e-3),
    # TI SCPS233E, section 6.5: ICC at 3.6 V with every input low, a magnet on each square.
    "TCA9554PWR": Load(0.6e-3, 0.6e-3),
    # ProTek 05150.R16, page 2: the leakage.
    "SRV05-4-P-T7": Load(5e-6, 5e-6),
    # The screen module behind its connector: the estimate of the voltage table.
    "HC-FPC-05-09-18RLTAG": Load(DISPLAY_AMPS, DISPLAY_AMPS),
    # Capacitors, bare copper, and the Pi socket, which is the source.
    "CC0603KRX7R9BB104": NOTHING,
    "CL21A106KAYNNNE": NOTHING,
    "test pad": NOTHING,
    "2.54-2*20": NOTHING,
}


def rail_load(board: Board) -> Load:
    """All parts at +3V3. A part that the table does not know raises a KeyError."""
    # The other end of a pull-up may be held at ground.
    pull_up_ohms = {
        part.reference: part.resistance_ohms
        for part in board.components()
        if isinstance(part, Resistor)
    }
    load = NOTHING
    for part in placed_parts(board):
        if BoardNet.THREE_VOLTS_THREE not in joined_pins(part).values():
            continue
        if part.reference in pull_up_ohms:
            amps = THREE_VOLTS_MAX / pull_up_ohms[part.reference]
            load += Load(amps, amps)
        else:
            load += LOADS[part.definition.product.part_number]
    return load


def test_the_loads_stay_below_what_the_voltage_table_counts_for_them() -> None:
    assert rail_load(BOARD).average < DISPLAY_AMPS + SENSOR_AMPS


def test_the_moment_in_which_all_sensors_sample_stays_inside_the_budget() -> None:
    # All 64 sensors wake together when the 3.3 V appear, and drift apart later.
    load = rail_load(BOARD)
    assert round(load.sampling, 2) == 0.28
    assert load.sampling < THREE_VOLT_BUDGET_AMPS


def test_a_resistor_across_the_rail_is_found() -> None:
    board = Board()
    rewire(
        board.strip_parts[Ref.DISPLAY_CLOCK_SERIES],
        {ResistorPin.TERMINAL_A: BoardNet.THREE_VOLTS_THREE},
    )
    load = rail_load(board)
    assert load.average > DISPLAY_AMPS + SENSOR_AMPS
    assert load.sampling > THREE_VOLT_BUDGET_AMPS


def test_a_load_without_a_current_in_the_table_is_found() -> None:
    board = Board()
    chip = board.strip_parts[Ref.LED_SWITCH]
    rewire(chip, {next(iter(chip.pins)): BoardNet.THREE_VOLTS_THREE})
    with pytest.raises(KeyError, match="TPS2553DBVR"):
        rail_load(board)
