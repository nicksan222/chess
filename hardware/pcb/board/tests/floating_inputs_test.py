"""No input may float: an undecided CMOS input wastes current and switches at random.

An input is held when its net reaches a supply, an output or a contact that brings a level
from outside, directly or through resistors. A capacitor alone holds nothing. An output that
can be switched off counts as absent, because that is the moment in which its net floats.
"""

from collections.abc import Iterator

from pcb.board.board import Board
from pcb.board.nets import UNUSED, BoardNet
from pcb.board.tests.reading import pin_name, pins_on, placed_parts, rewire
from pcb.harness import Circuit, Net, NoConnect, PinRole
from pcb.harness.components.resistor import Resistor, ResistorPin
from shared.electronics import Ahct125Pin, RaspberryPiHeaderPin, UsbCReceptaclePin
from shared.electronics.references import ComponentReference as Ref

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
    ends = [
        {part.net(pin) for pin in ResistorPin}
        for part in circuit.components()
        if isinstance(part, Resistor)
    ]
    while reached := {net for pair in ends if pair & held for net in pair - held}:
        held |= reached
    return held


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
        board.strip_parts[Ref.EFUSE_ENABLE_TOP],
        {ResistorPin.TERMINAL_B: BoardNet.GROUND},
    )
    rewire(
        board.strip_parts[Ref.EFUSE_ENABLE_BOTTOM],
        {ResistorPin.TERMINAL_A: BoardNet.GROUND},
    )
    assert pins_on(board, BoardNet.EFUSE_EN) == {"C154.1", "U74.1"}
    assert list(floating_inputs(board)) == ["U74.1"]
