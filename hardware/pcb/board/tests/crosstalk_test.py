"""Neighbours never push a quiet line so far that its receiver sees the other state.

Every line of the routed board is held by its weakest output while all lines beside it
switch at once. How strong and fast the strongest outputs are is assumed, so these are
calculated limits and no measurements. `noise_limits.py` has the levels and their sources.
"""

from collections import Counter
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

import pcbnew
import pytest

from pcb.board.copper_checks import SUPPLIES
from pcb.board.nets import BoardNet
from pcb.board.signals.crosstalk import LineNoise, Neighbours, line_noise, neighbours
from pcb.board.signals.noise_limits import SETTINGS, SIGNALS, Edge

from .clock_edges_test import DISPLAY_SETUP_SECONDS, PI_DISPLAY_CLOCK_HZ

# The lines that the level shifter of the screen module takes over at full speed.
SCREEN_LINES = (
    BoardNet.LCD_SCLK_R,
    BoardNet.LCD_MOSI_R,
    BoardNet.LCD_CS_N,
    BoardNet.LCD_DC,
)
# TXS0108E, SCES642L 5.3: its inputs want to be this close to ground, or to the supply.
SHIFTER_LOW_VOLTS, SHIFTER_BELOW_SUPPLY_VOLTS = 0.15, 0.4


@pytest.fixture(scope="module")
def beside(routed_file: Path) -> Neighbours:
    return neighbours(pcbnew.LoadBoard(str(routed_file)))


@pytest.fixture(scope="module")
def noises(beside: Neighbours) -> tuple[LineNoise, ...]:
    return line_noise(beside, SIGNALS)


def check_noise(noises: Iterable[LineNoise]) -> None:
    problems = [
        f"{noise.net.label} takes {1000 * noise.level.most_noise_volts:.0f} mV and gets "
        + " + ".join(
            f"{1000 * wave.max():.0f} from {neighbour.label}"
            for neighbour, wave in noise.waves.items()
        )
        for noise in noises
        if noise.volts > noise.level.most_noise_volts
    ]
    if problems:
        raise ValueError("; ".join(problems))


def test_every_net_is_a_supply_a_setting_or_a_signal_with_levels() -> None:
    assert Counter((*SUPPLIES, *SETTINGS, *SIGNALS)) == Counter(BoardNet)


def test_no_line_is_pushed_into_the_other_state(noises: tuple[LineNoise, ...]) -> None:
    assert {noise.net for noise in noises} >= set(SCREEN_LINES)
    check_noise(noises)


def test_no_signal_runs_beside_a_setting(beside: Neighbours) -> None:
    """Their dividers and capacitors decide when the power parts switch off."""
    settings = {net.label for net in SETTINGS}
    signals = {net.label for net, signal in SIGNALS.items() if signal.edges}
    assert not [pair for pair in beside if set(pair) & settings and set(pair) & signals]


def test_noise_on_the_screen_lines_is_over_before_the_next_clock_edge(
    noises: tuple[LineNoise, ...],
) -> None:
    """The level shifter asks for levels that noise of a fifth of a volt already leaves.

    No board could stay within them all the time. The noise of one clock edge has to be over
    when the screen needs its data for the next one, half a period later.
    """
    most_ns = 1e9 * (0.5 / PI_DISPLAY_CLOCK_HZ - DISPLAY_SETUP_SECONDS)
    judged = [noise for noise in noises if noise.net in SCREEN_LINES]
    assert len(judged) == 2 * len(SCREEN_LINES)
    for noise in judged:
        low = noise.level.towards is Edge.RISING
        volts = SHIFTER_LOW_VOLTS if low else SHIFTER_BELOW_SUPPLY_VOLTS
        quiet_ns = noise.quiet_after_ns(volts)
        assert 0 < quiet_ns < most_ns, f"{noise.net.label}: {quiet_ns:.1f} ns"


def test_lanes_of_the_screen_with_the_least_gap_are_too_close(
    beside: Neighbours,
) -> None:
    """0.4 mm from middle to middle leave 0.2 mm free, which no rule check minds."""
    closer = {
        nets: tuple(
            replace(stretch, centres_mm=stretch.centres_mm * 0.4 / 0.6)
            for stretch in stretches
        )
        for nets, stretches in beside.items()
    }
    with pytest.raises(ValueError, match="LCD_MOSI_R takes 990 mV and gets"):
        check_noise(line_noise(closer, SCREEN_LINES))
