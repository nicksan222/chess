"""Send bits through the ribbon and measure what arrives at the inputs of the screen module.

The network is linear, so a transfer is the sum of the edges of its two lines (`ribbon.py`).
The data changes when the clock falls, and the display reads it when the clock rises.

The backlight and the touch bus belong to other parts of the firmware and move at any time. So
their noise is added at its peak, wherever the transfer happens to be. All other lines rest
while bits are sent.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np
import numpy.typing as npt

from pcb.harness.checks.pcbnew.sheet_network import Array
from shared.electronics.display_connector import DisplayConnectorPin as Pin

from .clock_edges import MODULE_INPUT, PI_OUTPUT
from .ribbon import FALLING_ONLY, STEP_SECONDS, Responses

HIGH_VOLTS = PI_OUTPUT.volts
# Every change of the data follows on a short and on a long rest.
BITS = (0, 0, 0, 1, 0, 1, 1, 1, 0, 0, 0)
# These rest during a transfer, and may only move before and after it.
RESTING = (
    Pin.DISPLAY_SELECT_N,
    Pin.DISPLAY_RESET_N,
    Pin.DATA_OR_COMMAND,
    Pin.TOUCH_RESET_N,
)


@dataclass(frozen=True)
class Swing:
    """How far something lifts a resting line and how far it pulls it down, both positive."""

    up: float
    down: float

    def __add__(self, other: Swing) -> Swing:
        return Swing(self.up + other.up, self.down + other.down)


@dataclass(frozen=True)
class Arrival:
    """The narrowest that one corner of the ribbon leaves of a transfer.

    The data counts with the noise of the backlight and of the touch bus on top.
    """

    # From the data being there to the rising clock, and from that until the data leaves.
    setup_seconds: float
    hold_seconds: float
    # How long the clock surely stays at each of its levels.
    high_seconds: float
    low_seconds: float
    # The largest step back that an edge of the clock takes between the two levels.
    turns_back_volts: float
    # What clock and data reach.
    highest_volts: float
    lowest_volts: float
    # On the lines that rest while the bits are sent.
    resting: Mapping[Pin, Swing]


def noise_at_any_time(responses: Responses, watched: Pin) -> Swing:
    """The backlight, which moves both ways, and one line of the touch bus, which only falls."""
    backlight = responses.of(watched, Pin.BACKLIGHT)
    either = max(backlight.max().item(), -backlight.min().item())
    falls = [-responses.of(watched, moved) for moved in FALLING_ONLY]
    return Swing(
        either + max(fall.max().item() for fall in falls),
        either + max(-fall.min().item() for fall in falls),
    )


def noise_between_transfers(
    responses: Responses, watched: Pin, one_of: Iterable[Pin] = RESTING
) -> Swing:
    """The same with an edge of one resting line, which the firmware moves on its own."""
    edges = [responses.of(watched, moved) for moved in one_of if moved is not watched]
    either = max(abs(edge).max().item() for edge in edges)
    return Swing(either, either) + noise_at_any_time(responses, watched)


def send(responses: Responses, hertz: float) -> Arrival:
    half = round(0.5 / hertz / STEP_SECONDS)
    changes = _changes(half)
    clock, data, *others = (
        _received(responses, watched, changes, len(BITS) * 2 * half)
        for watched in (Pin.CLOCK, Pin.DATA_TO_DISPLAY, *RESTING)
    )
    noise = noise_at_any_time(responses, Pin.DATA_TO_DISPLAY)
    arrives = [
        _around_rising_clock(clock, data, noise, bit, half)
        for bit in range(1, len(BITS) - 1)
    ]
    # From one rising edge to the next, and from one falling edge to the next.
    rising, falling = (
        [
            slice(edge, edge + 2 * half)
            for edge in range(first, clock.size - 2 * half + 1, 2 * half)
        ]
        for first in (half, 2 * half)
    )
    return Arrival(
        setup_seconds=min(setup for setup, _ in arrives),
        hold_seconds=min(hold for _, hold in arrives),
        high_seconds=min(
            _longest(clock[period] > MODULE_INPUT.high_volts) for period in rising
        ),
        low_seconds=min(
            _longest(clock[period] < MODULE_INPUT.low_volts) for period in falling
        ),
        turns_back_volts=max(
            _turns_back(clock[edge : edge + half])
            for edge in range(half, clock.size - half, half)
        ),
        highest_volts=max(clock.max().item(), data.max().item()),
        lowest_volts=min(clock.min().item(), data.min().item()),
        resting={
            watched: Swing(seen.max().item(), -seen.min().item())
            + noise_at_any_time(responses, watched)
            for watched, seen in zip(RESTING, others, strict=True)
        },
    )


def arrival_seconds(responses: Responses, line: Pin) -> float:
    """How long after an edge of either direction the module reads the new level for good."""
    rises = responses.of(line, line)
    away = MODULE_INPUT.high_volts, HIGH_VOLTS - MODULE_INPUT.low_volts
    return (np.flatnonzero(rises < max(away)).max().item() + 1) * STEP_SECONDS


def _changes(half: int) -> list[tuple[Pin, int, int]]:
    """Every edge of a transfer: the line, the step, and 1 for up or -1 for down."""
    clock = [
        (Pin.CLOCK, (2 * bit + place) * half, direction)
        for bit in range(len(BITS))
        for place, direction in ((1, 1), (2, -1))
    ]
    data = [
        (Pin.DATA_TO_DISPLAY, 2 * bit * half, after - before)
        for bit, (before, after) in enumerate(pairwise(BITS), start=1)
        if after != before
    ]
    return clock + data


def _received(
    responses: Responses,
    watched: Pin,
    changes: Sequence[tuple[Pin, int, int]],
    steps: int,
) -> Array:
    volts = np.zeros(steps)
    for moved, start, direction in changes:
        edge = direction * responses.of(watched, moved)[: steps - start]
        volts[start : start + edge.size] += edge
        if edge.size:
            volts[start + edge.size :] += edge[-1]
    return volts


def _around_rising_clock(
    clock: Array, data: Array, noise: Swing, bit: int, half: int
) -> tuple[float, float]:
    """How long the data is there before the clock rises for the first time, and after it."""
    sent = (2 * bit + 1) * half
    rising = clock[sent : sent + half]
    first = sent + np.flatnonzero(rising > MODULE_INPUT.low_volts).min().item()
    last = sent + np.flatnonzero(rising < MODULE_INPUT.high_volts).max().item()
    wrong = (
        data < MODULE_INPUT.high_volts + noise.down
        if BITS[bit]
        else data > MODULE_INPUT.low_volts - noise.up
    )
    places = np.flatnonzero(wrong)
    before = places[places <= first]
    after = places[places > first]
    return (
        (first - before.max(initial=0).item()) * STEP_SECONDS,
        (after.min(initial=data.size).item() - last) * STEP_SECONDS,
    )


def _turns_back(edge: Array) -> float:
    """How far an edge falls behind what it reached before, counted between the levels only."""
    levels = MODULE_INPUT.low_volts, MODULE_INPUT.high_volts
    between = np.clip(edge, *levels)
    rising = between if edge[-1] > edge[0] else -between
    behind: Array = np.maximum.accumulate(rising) - rising
    return behind.max().item()


def _longest(stays: npt.NDArray[np.bool_]) -> float:
    """The longest stretch of true values."""
    borders = np.flatnonzero(np.diff(np.concatenate(([0], stays, [0]))))
    return (borders[1::2] - borders[::2]).max(initial=0).item() * STEP_SECONDS
