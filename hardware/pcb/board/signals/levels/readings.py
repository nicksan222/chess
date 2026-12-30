"""The worst voltage at every signal pin of the board, beside what the pin allows.

Each output holds its line low and, if it can, high. A line without an output that is always
on is also left alone, and then has to rest at a level of its own.
"""

from __future__ import annotations

import math
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, replace
from enum import Enum, StrEnum
from functools import cache
from itertools import product

from pcb.board.nets import BoardNet

from .lines import Line, Wiring
from .network import Branch, Network, Transistor, joined, solve
from .power_states import PowerState
from .raspberry_pi import Processor

# These nets rest low, so that the LEDs and the screen are dark until the firmware asks for
# them. Every other net rests high.
_RESTS_LOW = frozenset(
    net.label
    for net in (
        BoardNet.LED_SWITCH_EN,
        BoardNet.LCD_BL_PWM,
        BoardNet.LCD_BL_PWM_CABLE,
    )
)

# The resistance of a protection that conducts, in ohms. It is small beside any on the board.
_CONDUCTS = 0.01


class Rule(StrEnum):
    """What a pin asks of its line, worded for a message."""

    READS_LOW = "reads low up to"
    READS_HIGH = "reads high from"
    SURVIVES_VOLTS = "survives"
    SURVIVES_AMPS = "carries"
    ABSORBS_AMPS = "absorbs"


@dataclass(frozen=True, slots=True)
class Judged:
    """A value, and the limit that one rule sets for it."""

    rule: Rule
    value: float
    limit: float

    @property
    def margin(self) -> float:
        """How far the value is inside its limit. Negative: outside."""
        room = self.limit - self.value
        return -room if self.rule is Rule.READS_HIGH else room


@dataclass(frozen=True, slots=True)
class Reading:
    """The worst value at one pin by one rule."""

    pin: str
    net: str
    worst: Judged

    def __str__(self) -> str:
        in_amps = self.worst.rule in (Rule.SURVIVES_AMPS, Rule.ABSORBS_AMPS)
        unit = "A" if in_amps else "V"
        return (
            f"{self.pin} {self.worst.rule} {self.worst.limit:.3g} {unit}"
            f" but {self.net} has {self.worst.value:.3g} {unit}"
        )


def readings(wiring: Wiring, state: PowerState, processor: Processor) -> list[Reading]:
    """The worst reading of every pin and rule in one power state."""
    return [
        Reading(named.pins[seat], named.nets[named.line.seats[seat].node], worst)
        for named in wiring.lines(state, processor)
        for seat, worst in _worst_by_seat(
            named.line, state, tuple(_at_rest(net, state) for net in named.nets)
        )
    ]


def rival_outputs(wiring: Wiring, state: PowerState, processor: Processor) -> list[str]:
    """Lines on which one output drives high while another may drive low."""
    rivals: list[str] = []
    for named in wiring.lines(state, processor):
        can_drive_high = {
            name: seat.pin.drives_high is not None
            for name, seat in zip(named.pins, named.line.seats, strict=True)
            if seat.pin.drives_low and seat.rail in state.rails
        }
        if len(can_drive_high) > 1 and any(can_drive_high.values()):
            rivals.append(f"{' and '.join(can_drive_high)} drive {named.nets[0]}")
    return rivals


class _Level(Enum):
    LOW = "low"
    HIGH = "high"
    UNREAD = "unread"


def _at_rest(net: str, state: PowerState) -> _Level:
    if net in state.unread:
        return _Level.UNREAD
    return _Level.LOW if net in _RESTS_LOW else _Level.HIGH


@dataclass(frozen=True, slots=True)
class _Moment:
    """What each net has to be, and the seat that drives the line there, if any does."""

    levels: tuple[_Level, ...]
    seat: int | None = None
    driver: tuple[Branch, ...] = ()


@cache
def _worst_by_seat(
    line: Line, state: PowerState, at_rest: tuple[_Level, ...]
) -> tuple[tuple[int, Judged], ...]:
    """Try both ends of every supply, because a chip and its driver often share one."""
    worst: dict[tuple[int, Rule], Judged] = {}
    for corner in product(*state.rails.values()):
        volts = dict(zip(state.rails, corner, strict=True))
        for moment in _moments(line, volts, at_rest):
            for seat, judged in _judge(line, volts, moment):
                known = worst.get((seat, judged.rule))
                if known is None or judged.margin < known.margin:
                    worst[seat, judged.rule] = judged
    return tuple((seat, judged) for (seat, _), judged in worst.items())


def _moments(
    line: Line, volts: Mapping[str, float], at_rest: tuple[_Level, ...]
) -> Iterator[_Moment]:
    always_driven = False
    for index, seat in enumerate(line.seats):
        if seat.rail not in volts:
            continue
        if drive := seat.pin.drives_low:
            branch = Branch(seat.node, 0.0, drive.ohms)
            yield _Moment((_Level.LOW,) * line.nodes, index, (branch,))
        if drive := seat.pin.drives_high:
            always_driven = True
            branch = Branch(seat.node, volts[seat.rail], drive.ohms)
            yield _Moment((_Level.HIGH,) * line.nodes, index, (branch,))
    if not always_driven:
        yield _Moment(at_rest)


def _network(line: Line, volts: Mapping[str, float], moment: _Moment) -> Network:
    """Everything that holds a line in one moment. The driver is the first branch."""
    pulls: list[Branch] = []
    leakage = [0.0] * line.nodes
    for seat in line.seats:
        leakage[seat.node] += seat.pin.leakage_amps
        held_low = moment.levels[seat.node] is _Level.LOW
        for pull in seat.pin.pulls:
            if pull.rail is None and seat.rail not in volts:
                continue
            if ohms := pull.while_low if held_low else pull.while_high:
                rail_volts = volts.get(pull.rail or seat.rail, 0.0)
                source = rail_volts if pull.up else 0.0
                pulls.append(Branch(seat.node, source, ohms))
    to_rails = [
        Branch(node, volts.get(rail, 0.0), ohms) for node, rail, ohms in line.to_rails
    ]
    network = Network((*moment.driver, *pulls, *to_rails), line.links, tuple(leakage))
    transistors = [
        Transistor(
            shift.source,
            shift.drain,
            volts.get(shift.rail, 0.0),
            shift.threshold_volts,
            shift.ohms,
        )
        for shift in line.shifts
    ]
    return joined(network, transistors)


def _judge(
    line: Line, volts: Mapping[str, float], moment: _Moment
) -> Iterator[tuple[int, Judged]]:
    network = _network(line, volts, moment)
    node_volts = ((-math.inf, math.inf),) * line.nodes  # Of a line that nothing holds.
    if network.branches:
        node_volts = solve(network).volts
        yield from _strain(line, volts, moment, network)
    for index, seat in enumerate(line.seats):
        # An output need not read back what it sends.
        if seat.pin.reads is None or seat.rail not in volts or index == moment.seat:
            continue
        lowest, highest = node_volts[seat.node]
        low_up_to = seat.pin.reads.low_up_to.at(volts[seat.rail])
        high_from = seat.pin.reads.high_from.at(volts[seat.rail])
        if moment.levels[seat.node] is _Level.LOW:
            yield index, Judged(Rule.READS_LOW, highest, low_up_to)
        if moment.levels[seat.node] is _Level.HIGH:
            yield index, Judged(Rule.READS_HIGH, lowest, high_from)


def _strain(
    line: Line, volts: Mapping[str, float], moment: _Moment, network: Network
) -> Iterator[tuple[int, Judged]]:
    """What the pins have to survive.

    Leakage is left out: it comes from the chips' own supplies and lifts no line above them.
    """
    solution = solve(replace(network, leakage_amps=(0.0,) * line.nodes))
    for index, seat in enumerate(line.seats):
        if rating := seat.pin.survives_volts:
            _, highest = solution.volts[seat.node]
            limit = rating.at(volts.get(seat.rail, 0.0))
            if highest > limit and seat.pin.absorbs_amps and seat.rail not in volts:
                amps = _amps_into(seat.node, limit, network)
                yield index, Judged(Rule.ABSORBS_AMPS, amps, seat.pin.absorbs_amps)
            else:
                yield index, Judged(Rule.SURVIVES_VOLTS, highest, limit)
        if seat.pin.survives_amps and index == moment.seat:
            amps, *_ = solution.amps
            yield index, Judged(Rule.SURVIVES_AMPS, amps, seat.pin.survives_amps)


def _amps_into(node: int, volts: float, network: Network) -> float:
    """The current into the protection of a pin that holds its line at a voltage."""
    protection = Branch(node, volts, (_CONDUCTS, _CONDUCTS))
    held = replace(network, branches=(protection, *network.branches))
    amps, *_ = solve(held).amps
    return amps
