"""Where the input switch settles for a steady supply, worked out from the board's own parts.

The parts can be wrong or missing, so nothing here follows from the names of the parts, only
from the nets that they join. The chips are ideal: a comparator output is a closed or an open
contact, the clamp conducts from 0.6 V on, and the reference lets no more than its voltage
stand at its net. A state that repeats itself without an end counts as an open switch.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace

from pcb.board.nets import BoardNet
from pcb.harness import Net

from .input_switch import COMPARATOR_SUPPLY_VOLTS_MIN, REFERENCE_VOLTS
from .node_voltages import SHORT_OHMS, Link, node_volts

# TI SLCS005AH, 5.5: an output sinks 4 mA at 0.4 V.
LOW_OUTPUT_OHMS = 100.0
# Same sheet: the two comparators draw about 0.5 mA at 5 V.
COMPARATOR_LOAD = Link(BoardNet.COMPARATOR_SUPPLY, BoardNet.GROUND, 10e3)
CLAMP_OHMS, CLAMP_BASE_VOLTS = 5.0, 0.6
# Typical transistors carry 5 A at this gate voltage: Diodes DS35416, figure 1 (DMP4015SSS), and
# Vishay 62016, page 3 (SQ4401CEY).
GATE_VOLTS_MIN = 3.0
CLOSED_ROCKER = Link(BoardNet.ROCKER_SUPPLY, BoardNet.ROCKER_ON, SHORT_OHMS)
_STEPS_MAX = 20


@dataclass(frozen=True)
class Diode:
    """A part that conducts one way, here without a loss."""

    anode: Net
    cathode: Net


@dataclass(frozen=True)
class SwitchState:
    """Whether the switch conducts, and which outputs pull down."""

    closed: bool
    too_high: bool = True
    too_low: bool = True
    # Which of the diodes conduct, in their order.
    conducting: tuple[bool, ...] = ()


# After a plug the wait capacitor holds the switch open. After hours of work it is closed.
JUST_PLUGGED_IN = SwitchState(closed=False)
RUNNING = SwitchState(closed=True, too_high=False, too_low=False)


@dataclass(frozen=True)
class SteadySwitch:
    """The resistors and diodes that stand on the board, and what is connected to it."""

    links: tuple[Link, ...]
    diodes: tuple[Diode, ...]
    supply_volts: float

    def settle(self, state: SwitchState) -> SwitchState:
        """Let the comparators, the clamp and the transistor follow each other to the end."""
        state = replace(state, conducting=(True,) * len(self.diodes))
        for _ in range(_STEPS_MAX):
            following = self._next(state)
            if following == state:
                return state
            state = following
        return replace(state, closed=False)

    def _next(self, state: SwitchState) -> SwitchState:
        volts = self._volts(state)
        alive = (
            _volts_at(volts, BoardNet.COMPARATOR_SUPPLY) >= COMPARATOR_SUPPLY_VOLTS_MIN
        )
        reference = _volts_at(volts, BoardNet.REFERENCE)
        gate = volts.get(BoardNet.SWITCH_GATE, self.supply_volts)
        return SwitchState(
            closed=self.supply_volts - gate >= GATE_VOLTS_MIN,
            too_high=alive and _volts_at(volts, BoardNet.OVERVOLTAGE_SENSE) > reference,
            too_low=alive and _volts_at(volts, BoardNet.LOW_SUPPLY_SENSE) < reference,
            conducting=tuple(
                # Nothing flows into a net that floats.
                _volts_at(volts, diode.anode) > volts.get(diode.cathode, math.inf)
                for diode in self.diodes
            ),
        )

    def _volts(self, state: SwitchState) -> dict[Net, float]:
        links = [*self.links]
        for low, output in (
            (state.too_high, BoardNet.OVERVOLTAGE_N),
            (state.too_low, BoardNet.SUPPLY_GOOD),
        ):
            if low:
                links.append(Link(output, BoardNet.GROUND, LOW_OUTPUT_OHMS))
        links += [
            Link(diode.anode, diode.cathode, SHORT_OHMS)
            for diode, conducts in zip(self.diodes, state.conducting, strict=True)
            if conducts
        ]
        sources: dict[Net, float] = {
            BoardNet.GROUND: 0.0,
            BoardNet.VBUS: self.supply_volts,
            BoardNet.FIVE_VOLTS: self.supply_volts if state.closed else 0.0,
        }
        volts = node_volts(links, sources)
        # A base that nothing pulls to VBUS conducts by the leakage of the outputs alone.
        base_volts = self.supply_volts - CLAMP_BASE_VOLTS
        if _volts_at(volts, BoardNet.SWITCH_BASE) < base_volts:
            links.append(Link(BoardNet.VBUS, BoardNet.SWITCH_GATE, CLAMP_OHMS))
            sources[BoardNet.SWITCH_BASE] = base_volts
        if _volts_at(volts, BoardNet.REFERENCE) > REFERENCE_VOLTS.typical:
            sources[BoardNet.REFERENCE] = REFERENCE_VOLTS.typical
        return node_volts(links, sources)


def _volts_at(volts: Mapping[Net, float], net: Net) -> float:
    """A net that nothing holds counts as one at ground."""
    return volts.get(net, 0.0)


def steady_switch(
    links: Iterable[Link],
    diodes: Iterable[Diode],
    supply_volts: float,
    *,
    rocker_closed: bool = True,
) -> SteadySwitch:
    """The same without the parts that carry no steady current."""
    conducting = [link for link in links if math.isfinite(link.ohms)]
    conducting.append(COMPARATOR_LOAD)
    if rocker_closed:
        conducting.append(CLOSED_ROCKER)
    return SteadySwitch(tuple(conducting), tuple(diodes), supply_volts)
