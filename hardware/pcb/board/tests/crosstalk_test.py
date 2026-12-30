"""Neighbours never push a quiet line so far that its receiver sees the other state.

Every line of the routed board is held by its weakest output while all lines beside it
switch at once. How strong and fast the strongest outputs are is assumed, so these are
calculated limits and no measurements. `noise_limits.py` has the levels and their sources.
"""

from collections import Counter
from collections.abc import Collection, Iterable, Iterator
from dataclasses import replace
from pathlib import Path

import pcbnew
import pytest

from pcb.board.copper_checks import SUPPLIES
from pcb.board.nets import BoardNet
from pcb.board.signals.crosstalk import LineNoise, Neighbours, line_noise, neighbours
from pcb.board.signals.noise_limits import SETTINGS, SIGNALS, Edge
from pcb.board.signals.picture_transfer import (
    Swing,
    noise_at_any_time,
    noise_between_transfers,
    send,
)
from pcb.board.signals.ribbon import DRIVER_OHMS, SCREEN_LINES, corners, responses
from shared.electronics.display_connector import DISPLAY_CLOCK_HZ_MAX
from shared.electronics.display_connector import DisplayConnectorPin as Pin

# The long track of each line that a transfer of a picture needs.
SCREEN_TRACKS = {
    Pin.CLOCK: BoardNet.LCD_SCLK_R,
    Pin.DATA_TO_DISPLAY: BoardNet.LCD_MOSI_R,
    Pin.DISPLAY_SELECT_N: BoardNet.LCD_CS_N,
    Pin.DATA_OR_COMMAND: BoardNet.LCD_DC,
    Pin.DISPLAY_RESET_N: BoardNet.LCD_RST_N,
    Pin.TOUCH_RESET_N: BoardNet.TOUCH_RST_N,
}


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
    assert {noise.net for noise in noises} >= set(SCREEN_TRACKS.values())
    check_noise(noises)


def test_no_signal_runs_beside_a_setting(beside: Neighbours) -> None:
    """Their dividers and capacitors decide when the power parts switch off."""
    settings = {net.label for net in SETTINGS}
    signals = {net.label for net, signal in SIGNALS.items() if signal.edges}
    assert not [pair for pair in beside if set(pair) & settings and set(pair) & signals]


def ribbon_noise() -> Iterator[tuple[Pin, Swing, Collection[BoardNet]]]:
    """What the ribbon adds to a line, and which tracks stand still while it does.

    The strongest output makes the most noise. The firmware moves the chip select and the line
    for data or command one after the other, and only while the clock rests.
    """
    movers = Pin.DISPLAY_SELECT_N, Pin.DATA_OR_COMMAND
    for corner in corners(DRIVER_OHMS[:1]):
        answers = responses(corner, SCREEN_LINES)
        for pin, swing in send(answers, DISPLAY_CLOCK_HZ_MAX).resting.items():
            yield pin, swing, ()
        yield Pin.DATA_TO_DISPLAY, noise_at_any_time(answers, Pin.DATA_TO_DISPLAY), ()
        for moved, still in (movers, movers[::-1]):
            swing = noise_between_transfers(answers, Pin.CLOCK, (moved,))
            yield Pin.CLOCK, swing, (SCREEN_TRACKS[still],)


def test_the_noise_of_the_board_leaves_room_for_that_of_the_ribbon(
    noises: tuple[LineNoise, ...],
) -> None:
    """Both count in full and at the same moment, although the resistor between them takes
    much of the first away."""
    judged = {
        (noise.net, noise.level.towards): noise
        for noise in noises
        if noise.net in SCREEN_TRACKS.values()
    }
    assert len(judged) == 2 * len(SCREEN_TRACKS)
    seen: set[Pin] = set()
    for pin, swing, still in ribbon_noise():
        for towards, of_ribbon in ((Edge.RISING, swing.up), (Edge.FALLING, swing.down)):
            noise = judged[SCREEN_TRACKS[pin], towards]
            of_board = sum(
                wave.max().item()
                for net, wave in noise.waves.items()
                if net not in still
            )
            assert of_board + of_ribbon < noise.level.most_noise_volts, pin.name
        seen.add(pin)
    assert seen == set(SCREEN_TRACKS)


def test_lanes_of_the_screen_with_the_least_gap_are_too_close(
    beside: Neighbours,
) -> None:
    """0.364 mm from middle to middle leave 0.2 mm beside clock and data, and no rule check
    minds. The clock has the chip select on one side of it and the backlight on the other.
    """
    closer = {
        nets: tuple(
            replace(stretch, centres_mm=stretch.centres_mm * 0.364 / 0.6)
            for stretch in stretches
        )
        for nets, stretches in beside.items()
    }
    with pytest.raises(ValueError, match="LCD_SCLK_R takes 800 mV and gets"):
        check_noise(line_noise(closer, SCREEN_TRACKS.values()))
