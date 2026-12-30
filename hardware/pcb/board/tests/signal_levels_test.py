"""Every signal line has a level that each pin on it reads and survives, in every power state.

Calculated from the tables in `signals/levels`, at the worst end of every supply and tolerance
and for every chip that is behind the header of an approved Raspberry Pi. Edges, noise and the
board's copper are not part of it, and some values are estimates that the tables name.
"""

from dataclasses import replace

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.signals.levels.attached import SCREEN, SCREEN_SUPPLY
from pcb.board.signals.levels.chips import CHIPS
from pcb.board.signals.levels.lines import ANALOG_NETS, Wiring
from pcb.board.signals.levels.pins import Pull
from pcb.board.signals.levels.power_states import (
    POWER_STATES,
    RUNNING,
    WITH_ADAPTER,
    PowerState,
)
from pcb.board.signals.levels.raspberry_pi import (
    BCM2711,
    BCM2837,
    PI_PULL_UP_OHMS,
    PI_READS,
    PI_SURVIVES_TOGETHER_AMPS,
    PROCESSORS,
    RP1,
    WEAKEST_PI_OUTPUT_OHMS,
    Processor,
    raspberry_pi,
)
from pcb.board.signals.levels.readings import Reading, Rule, readings, rival_outputs
from pcb.board.tests.faults import miswired
from pcb.board.tests.reading import pins_on
from shared.electronics.raspberry_pi_header import RaspberryPiHeaderPin

BOARD = Board()
WIRING = Wiring(BOARD)
EVERY_PI = pytest.mark.parametrize(
    "processor", [BCM2837, BCM2711, RP1], ids=["3B", "4B", "5"]
)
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
    assert sum(amps.values()) < PI_SURVIVES_TOGETHER_AMPS


def test_the_board_counts_with_the_worst_of_all_models() -> None:
    """All of these are the values of a 4B, but for the weakest pull-up, that of a Pi 5."""
    assert PI_READS.at(3.3) == (0.8, 2.0)
    assert WEAKEST_PI_OUTPUT_OHMS == 0.4 / 2e-3
    assert PI_PULL_UP_OHMS == (18e3, 86e3)


def test_a_pi_5_pulls_up_and_down_with_different_strengths() -> None:
    """The fault line of the LEDs is pulled down after a reset, and up by the firmware."""
    in_reset, running = (
        raspberry_pi(RP1, firmware_runs=runs).pins[
            RaspberryPiHeaderPin.LED_FAULT_N_GPIO16
        ]
        for runs in (False, True)
    )
    assert in_reset.pulls == (Pull((35e3, 98e3), (35e3, 98e3), up=False),)
    assert running.pulls == (Pull((37e3, 86e3), (37e3, 86e3)),)


def test_every_pin_on_a_signal_line_has_a_table() -> None:
    assert WIRING.unjudged(WITH_ADAPTER, BCM2837) == set()


def test_every_pin_has_a_rating() -> None:
    """What a pin without one gets is not judged, and nothing says so.

    The serial adapter alone has none, because no model is approved.
    """
    tables = {"SCREEN": SCREEN, **CHIPS}
    assert [
        f"{name}.{number}"
        for name, chip in tables.items()
        for number, pin in chip.pins.items()
        if pin.survives_volts is None
    ] == []


def test_the_screen_module_lifts_its_touch_bus_with_two_pull_ups() -> None:
    """Both count while the line is low. While it is high, only the one to 5 V reaches it.

    While it is low, the module sends 0.77 mA through 353 ohm of resistor and MOSFET. The Pi
    takes them and 0.49 mA from the other pull-ups with its 200 ohm: 0.27 V and 0.25 V in a row.
    """
    three_volts, five_volts = (3.3, 3.3), (5.0, 5.0)
    rails = {
        BoardNet.THREE_VOLTS_THREE.label: three_volts,
        BoardNet.SCREEN_5V.label: five_volts,
        SCREEN_SUPPLY: three_volts,
    }
    found = {
        reading.worst.rule: reading.worst.value
        for reading in readings(WIRING, replace(RUNNING, rails=rails), BCM2711)
        if reading.pin == "J5.10"
    }
    assert round(found[Rule.READS_LOW], 2) == 0.52
    assert round(found[Rule.SURVIVES_VOLTS], 2) == 5.0


def lines_without_a_reader() -> list[tuple[str, ...]]:
    return [
        named.nets
        for named in Wiring(BOARD).lines(WITH_ADAPTER, BCM2837)
        if not any(seat.pin.reads for seat in named.line.seats)
    ]


def test_every_signal_line_has_a_reader() -> None:
    assert not lines_without_a_reader()


def test_a_line_without_a_reader_is_found() -> None:
    with miswired(BOARD, {"J1.36": "open"}):
        assert lines_without_a_reader() == [("LED_FAULT_N",)]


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
