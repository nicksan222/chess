"""No input may float: an undecided CMOS input wastes current and switches at random.

An input is held when its net reaches a supply, an output or a contact that brings a level
from outside, directly, through resistors, or through a diode that passes the current on. A
capacitor alone holds nothing. An output that can be switched off counts as absent, because
that is the moment in which its net floats.
"""

from collections.abc import Iterator
from enum import StrEnum
from itertools import permutations

from pcb.board.board import Board
from pcb.board.nets import UNUSED, BoardNet
from pcb.board.tests.reading import pin_name, pins_on, placed_parts, rewire
from pcb.components.power.signal_diode import SignalDiode
from pcb.harness import BoardComponent, Circuit, Net, NoConnect, PinRole
from pcb.harness.components.resistor import Resistor, ResistorPin
from shared.electronics import Ahct125Pin, RaspberryPiHeaderPin, UsbCReceptaclePin
from shared.electronics.references import ComponentReference as Ref
from shared.electronics.signal_diode import SignalDiodePin

# The Pi sets or pulls each of its pins, and the socket brings the supply and the ground.
OUTSIDE = (RaspberryPiHeaderPin, UsbCReceptaclePin)
ALWAYS_DRIVEN = (PinRole.OUTPUT, PinRole.POWER_OUTPUT)


def held_nets[AnyNet: Net](circuit: Circuit[AnyNet]) -> set[Net]:
    parts = placed_parts(circuit)
    held = {
        part.net(pin)
        for part in parts
        for pin, connection in part.pins.items()
        if not isinstance(connection, NoConnect)
        and (
            part.definition.pin_roles[pin] in ALWAYS_DRIVEN
            or part.definition.pin_type in OUTSIDE
        )
    }
    ways = {
        (part.net(start), part.net(end))
        for part in parts
        for start, end in _ways_through(part)
    }
    while reached := {end for start, end in ways if start in held} - held:
        held |= reached
    return held


def _ways_through(part: BoardComponent[StrEnum]) -> tuple[tuple[StrEnum, StrEnum], ...]:
    """From which pin to which one a part passes a level on."""
    if isinstance(part, Resistor):
        return tuple(permutations(ResistorPin, 2))
    if isinstance(part, SignalDiode):
        return ((SignalDiodePin.ANODE, SignalDiodePin.CATHODE),)
    return ()


def floating_inputs[AnyNet: Net](circuit: Circuit[AnyNet]) -> Iterator[str]:
    held = held_nets(circuit)
    for part in placed_parts(circuit):
        for pin, role in part.definition.pin_roles.items():
            if role is not PinRole.INPUT:
                continue
            open_pin = isinstance(part.pins[pin], NoConnect)
            if open_pin or part.net(pin) not in held:
                yield pin_name(part.endpoint(pin))


def test_no_input_of_the_board_floats() -> None:
    assert not list(floating_inputs(Board()))


def test_an_open_input_is_found() -> None:
    board = Board()
    rewire(
        board.strip_parts[Ref.LED_LEVEL_SHIFTER], {Ahct125Pin.BUFFER_3_INPUT: UNUSED}
    )
    assert list(floating_inputs(board)) == ["U5.9"]


def test_an_input_without_its_pull_down_is_found() -> None:
    # The buffer lets go of the first LED whenever it has no supply.
    board = Board()
    rewire(
        board.strip_parts[Ref.LED_DATA_PULL_DOWN],
        {ResistorPin.TERMINAL_A: BoardNet.GROUND},
    )
    assert list(floating_inputs(board)) == ["U6.1"]


def test_a_capacitor_does_not_hold_an_input() -> None:
    board = Board()
    rewire(
        board.strip_parts[Ref.OVERVOLTAGE_TOP],
        {ResistorPin.TERMINAL_B: BoardNet.GROUND},
    )
    rewire(
        board.strip_parts[Ref.OVERVOLTAGE_BOTTOM],
        {ResistorPin.TERMINAL_A: BoardNet.GROUND},
    )
    assert pins_on(board, BoardNet.OVERVOLTAGE_SENSE) == {"C144.1", "U80.2"}
    assert list(floating_inputs(board)) == ["U80.2"]


def test_a_diode_holds_nothing_against_its_direction() -> None:
    # Turned round, it cuts the comparators and their reference off from the supply.
    board = Board()
    rewire(
        board.strip_parts[Ref.COMPARATOR_DIODE],
        {
            SignalDiodePin.ANODE: BoardNet.COMPARATOR_SUPPLY,
            SignalDiodePin.CATHODE: BoardNet.COMPARATOR_FEED,
        },
    )
    assert set(floating_inputs(board)) == {"U80.3", "U80.6"}
