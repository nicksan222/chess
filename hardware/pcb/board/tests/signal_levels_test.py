"""Every signal line has a level that each pin on it reads and survives, in every power state.

Calculated from the tables in `signals/levels`, at the worst end of every supply and tolerance
and for both processors of the approved Raspberry Pi models. Edges, noise and the board's
copper are not part of it, and some values are estimates that the tables name.
"""

from dataclasses import replace

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.signals.levels.lines import ANALOG_NETS, Wiring
from pcb.board.signals.levels.power_states import (
    POWER_STATES,
    WITH_ADAPTER,
    PowerState,
)
from pcb.board.signals.levels.raspberry_pi import (
    BCM2711,
    BCM2837,
    PROCESSORS,
    Processor,
)
from pcb.board.signals.levels.readings import Reading, Rule, readings, rival_outputs
from pcb.board.tests.reading import pins_on

BOARD = Board()
WIRING = Wiring(BOARD)
EVERY_PI = pytest.mark.parametrize("processor", [BCM2837, BCM2711], ids=["3B", "4B"])
EVERY_STATE = pytest.mark.parametrize(
    "state", POWER_STATES, ids=[state.name for state in POWER_STATES]
)


def outside(state: PowerState, processor: Processor) -> list[Reading]:
    return [
        reading
        for reading in readings(WIRING, state, processor)
        if reading.worst.margin < 0
    ]


@EVERY_PI
@EVERY_STATE
def test_every_pin_reads_and_survives_its_line(
    state: PowerState, processor: Processor
) -> None:
    assert list(map(str, outside(state, processor))) == []


@EVERY_PI
@EVERY_STATE
def test_no_output_works_against_another(
    state: PowerState, processor: Processor
) -> None:
    assert rival_outputs(WIRING, state, processor) == []


@EVERY_PI
def test_the_pi_can_carry_all_its_lines_at_once(processor: Processor) -> None:
    amps = {
        reading.pin: reading.worst.value
        for reading in readings(WIRING, WITH_ADAPTER, processor)
        if reading.worst.rule is Rule.SURVIVES_AMPS
    }
    assert len(amps) == 15  # All lines but the four that the Pi only reads.
    # "GPIO on Raspberry Pi": 50 mA from all pins together.
    assert sum(amps.values()) < 50e-3


def test_every_pin_on_a_signal_line_has_a_table() -> None:
    assert WIRING.unjudged(WITH_ADAPTER, BCM2837) == set()


def test_only_the_fault_line_of_the_efuse_has_no_reader() -> None:
    # A person reads it with a meter at TP17.
    assert [
        named.nets
        for named in WIRING.lines(WITH_ADAPTER, BCM2837)
        if not any(seat.pin.reads for seat in named.line.seats)
    ] == [("EFUSE_FAULT_N",)]


def test_no_net_is_called_analogue_that_the_board_lost() -> None:
    assert all(pins_on(BOARD, BoardNet(net)) for net in ANALOG_NETS)


@EVERY_STATE
def test_no_net_is_excused_without_need(state: PowerState) -> None:
    strict = replace(state, unread=frozenset())
    assert state.unread == {
        reading.net
        for processor in PROCESSORS
        for reading in outside(strict, processor)
        if reading.worst.rule in (Rule.READS_LOW, Rule.READS_HIGH)
    }
