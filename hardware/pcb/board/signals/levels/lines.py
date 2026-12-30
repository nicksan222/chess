"""Take the signal lines out of a circuit: which pins and resistors each of them joins.

Nets that a resistor or a level shifter joins form one line, because each of them moves the
others.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import cast

from pcb.board.nets import BoardNet
from pcb.harness import BoardComponent, Circuit, NetConnection
from pcb.harness.components.resistor import Resistor

from .attached import SCREEN, SERIAL_ADAPTER
from .chips import CHIPS, LEVEL_SHIFTERS
from .network import Link
from .pins import Chip, Pin, Range, within
from .power_states import PowerState
from .raspberry_pi import Processor, raspberry_pi

RAILS = frozenset(
    net.label
    for net in (
        BoardNet.FIVE_VOLTS,
        BoardNet.SCREEN_5V,
        BoardNet.LED_5V,
        BoardNet.THREE_VOLTS_THREE,
        BoardNet.GROUND,
    )
)
# These set how the power parts work or tell their state. Their voltages are no logic levels, and
# none of them moves fast. The first one moves only while a cable is plugged in.
POWER_SETTINGS = (
    BoardNet.INPUT_DAMPING,
    BoardNet.USB_CC1,
    BoardNet.USB_CC2,
    BoardNet.ROCKER_SUPPLY,
    BoardNet.ROCKER_ON,
    BoardNet.SWITCH_GATE,
    BoardNet.SWITCH_RAMP,
    BoardNet.SWITCH_BASE,
    BoardNet.COMPARATOR_FEED,
    BoardNet.COMPARATOR_SUPPLY,
    BoardNet.REFERENCE,
    BoardNet.OVERVOLTAGE_SENSE,
    BoardNet.OVERVOLTAGE_N,
    BoardNet.LOW_SUPPLY_SENSE,
    BoardNet.SUPPLY_GOOD,
    BoardNet.SWITCH_WAIT,
    BoardNet.LED_SWITCH_ILIM,
)
# The tests of the power entry and the LED supply cover these. The plug is among them, because it
# may carry far more than the pins of a chip survive.
ANALOG_NETS = frozenset(net.label for net in (BoardNet.VBUS, *POWER_SETTINGS))
# Capacitors carry no steady current, and test pads carry none at all.
_WITHOUT_LEVELS = ("CAP_", "COPPER_TEST_PAD")


@dataclass(frozen=True, slots=True)
class _Part:
    """A part that is not a resistor. Its nets are listed by pin, without the open pins."""

    reference: str
    product: str
    nets: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class _Resistor:
    reference: str
    nets: tuple[str, ...]
    ohms: Range


@dataclass(frozen=True, slots=True)
class _Shifter:
    """A MOSFET that joins two sides of a line while the line is low."""

    reference: str
    gate: str
    sides: tuple[str, str]  # Source and drain.
    threshold_volts: float
    ohms: Range


@dataclass(frozen=True, slots=True)
class Shift:
    """The same between two nodes of a line. The rail is that of the gate."""

    source: int
    drain: int
    rail: str
    threshold_volts: float
    ohms: Range


@dataclass(frozen=True, slots=True)
class Seat:
    """One pin of a line: the net it is on, and the rail that supplies its chip."""

    node: int
    rail: str
    pin: Pin


@dataclass(frozen=True, slots=True)
class Line:
    """The electrical side of a line, without names, so that equal lines compare equal."""

    nodes: int
    seats: tuple[Seat, ...]
    links: tuple[Link, ...]
    shifts: tuple[Shift, ...]
    to_rails: tuple[tuple[int, str, Range], ...]


@dataclass(frozen=True, slots=True)
class NamedLine:
    """A line, the net of each node, and the name of each seat as in "U76.4"."""

    nets: tuple[str, ...]
    pins: tuple[str, ...]
    line: Line


class Wiring:
    """The parts, the resistors and the signal lines of a circuit, read once."""

    def __init__(self, circuit: Circuit[BoardNet]) -> None:
        self._parts: list[_Part] = []
        self._resistors: list[_Resistor] = []
        self._shifters: list[_Shifter] = []
        signals: set[str] = set()
        for part in cast(tuple[BoardComponent[StrEnum], ...], circuit.components()):
            nets = {
                endpoint.pin: connection.net.label
                for endpoint, connection in part.pin_connections()
                if isinstance(connection, NetConnection)
            }
            signals |= set(nets.values()) - RAILS - ANALOG_NETS
            if isinstance(part, Resistor):
                ohms = within(part.resistance_ohms, part.tolerance_percent / 100)
                resistor = _Resistor(part.reference, tuple(nets.values()), ohms)
                self._resistors.append(resistor)
                continue
            product = part.definition.product.key
            if shifter := LEVEL_SHIFTERS.get(product):
                self._shifters.append(
                    _Shifter(
                        part.reference,
                        nets[shifter.gate],
                        (nets[shifter.source], nets[shifter.drain]),
                        shifter.threshold_volts,
                        shifter.ohms,
                    )
                )
            else:
                self._parts.append(_Part(part.reference, product, nets))
        pairs = [
            *(set(each.nets) for each in self._resistors),
            *(set(each.sides) for each in self._shifters),
        ]
        self._lines = _joined(signals, pairs)

    def lines(self, state: PowerState, processor: Processor) -> list[NamedLine]:
        """Every signal line, with the pins that a table describes."""
        seats = self._seats_by_net(state, processor)
        return [
            NamedLine(
                nets,
                tuple(name for net in nets for name, _, _ in seats[net]),
                self._line(nets, seats),
            )
            for nets in self._lines
        ]

    def unjudged(self, state: PowerState, processor: Processor) -> set[str]:
        """What the tables cannot judge.

        That is a pin on a signal net without an entry, a line without any described pin, a
        described pin or a resistor that joins a signal to an analogue net, and a level
        shifter whose gate is on no supply.
        """
        lines = self.lines(state, processor)
        seats = self._seats_by_net(state, processor)
        signals = {net for line in lines for net in line.nets}
        described = {pin for line in lines for pin in line.pins}
        return (
            {net for line in lines if not line.pins for net in line.nets}
            | {
                f"{part.reference}.{pin}"
                for part in self._parts
                if not part.product.startswith(_WITHOUT_LEVELS)
                for pin, net in part.nets.items()
                if net in signals and f"{part.reference}.{pin}" not in described
            }
            | {name for net in ANALOG_NETS for name, _, _ in seats.get(net, ())}
            | {
                resistor.reference
                for resistor in self._resistors
                if signals & set(resistor.nets) and ANALOG_NETS & set(resistor.nets)
            }
            | {each.reference for each in self._shifters if each.gate not in RAILS}
        )

    def _seats_by_net(
        self, state: PowerState, processor: Processor
    ) -> Mapping[str, list[tuple[str, str, Pin]]]:
        """The name, the rail and the table entry of every described pin."""
        seats: defaultdict[str, list[tuple[str, str, Pin]]] = defaultdict(list)
        for part in self._parts:
            if chip := _chip_at(part.product, state, processor):
                rail = part.nets.get(chip.supply_pin, chip.supply_pin)
                for number, pin in chip.pins.items():
                    if net := part.nets.get(number):
                        seats[net].append((f"{part.reference}.{number}", rail, pin))
        return seats

    def _line(
        self, nets: tuple[str, ...], seats: Mapping[str, list[tuple[str, str, Pin]]]
    ) -> Line:
        node = {net: index for index, net in enumerate(nets)}
        links: list[Link] = []
        to_rails: list[tuple[int, str, Range]] = []
        for resistor in self._resistors:
            ends = [node[net] for net in resistor.nets if net in node]
            rails = [net for net in resistor.nets if net in RAILS]
            if len(ends) == 2:
                links.append(Link(ends[0], ends[1], resistor.ohms))
            elif ends and rails:
                to_rails.append((ends[0], rails[0], resistor.ohms))
        return Line(
            len(nets),
            tuple(
                Seat(node[net], rail, pin)
                for net in nets
                for _, rail, pin in seats[net]
            ),
            tuple(links),
            tuple(
                Shift(
                    node[each.sides[0]],
                    node[each.sides[1]],
                    each.gate,
                    each.threshold_volts,
                    each.ohms,
                )
                for each in self._shifters
                if set(each.sides) <= node.keys()
            ),
            tuple(to_rails),
        )


def _joined(nets: Iterable[str], pairs: Iterable[set[str]]) -> list[tuple[str, ...]]:
    """Sort nets into groups that the pairs hold together."""
    groups = {net: frozenset({net}) for net in nets}
    for pair in pairs:
        if pair <= groups.keys():
            group = frozenset[str]().union(*(groups[net] for net in pair))
            groups.update(dict.fromkeys(group, group))
    return sorted(tuple(sorted(group)) for group in set(groups.values()))


def _chip_at(product: str, state: PowerState, processor: Processor) -> Chip | None:
    """The table of a chip, or of what is plugged into a connector."""
    match product:
        case "PI_SOCKET":
            return raspberry_pi(processor, firmware_runs=state.firmware_runs)
        case "DISPLAY_CONNECTOR":
            return SCREEN if state.screen else None
        case "UART_PADS":
            return SERIAL_ADAPTER if state.adapter else None
        case _:
            return CHIPS.get(product)
