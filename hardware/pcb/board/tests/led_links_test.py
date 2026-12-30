"""Every link between two LEDs passes each edge on once, and clock pulses survive all 63.

The clock is judged by what all links together take from it, and data by its time in front of
the clock: `led_links.py` says why. Simulated in ngspice with the lengths and widths of the
routed board. The strength of an LED's output is an assumption; no sheet states it.
"""

from dataclasses import replace
from functools import cache
from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet, led_link
from pcb.board.signals.clock_edges import FastLine, edge_programs, track
from pcb.board.signals.led_links import LINKS, led_link_nets, led_links
from pcb.harness.base.spice.render.program import run_program
from pcb.harness.checks.pcbnew.net_routes import NetRoute, net_routes
from shared.electronics.sk9822 import CLOCK_HZ_MAX
from shared.tests.test_firmware_leds import LEDS, firmware_constant

FIRMWARE_HZ = firmware_constant((LEDS / "chain.rs").read_text(), "SPI_HERTZ")
# Half a period of the 15 MHz on page 3 of SK9822-001 Rev B/1. SPC/SK9822 Rev 01, page 4,
# asks for more than 30 ns, and for data more than 10 ns ahead of the clock.
LAST_PULSE_SECONDS = 33.4e-9
SETUP_SECONDS = 10e-9
# A link comes to rest within any half period, so the clock does not change what it loses.
# A faster one than that of the firmware takes less time to simulate, and it is stricter: a
# bit then has to pass a link as a whole clock pulse would.
SIMULATED_HZ = 10e6


@pytest.fixture(scope="module")
def routes(routed_file: Path) -> dict[str, NetRoute]:
    return net_routes(pcbnew.LoadBoard(str(routed_file)), led_link_nets())


@pytest.fixture(scope="module")
def lines(routes: dict[str, NetRoute], routed_board: Board) -> dict[BoardNet, FastLine]:
    return led_links(routed_board, routes)


@cache
def run_all(line: FastLine) -> tuple[dict[str, float], ...]:
    return tuple(map(run_program, edge_programs(line, SIMULATED_HZ)))


def pulse_loss_seconds(line: FastLine) -> float:
    """How much shorter the next LED sees a pulse, at most."""
    shortest = min(result["result_pulse"] for result in run_all(line))
    return 0.5 / SIMULATED_HZ - shortest


def chain_seconds(
    lines: dict[BoardNet, FastLine], hertz: float
) -> tuple[list[float], float]:
    """How long data stands before the clock at each LED behind the first, and what the
    last LED sees of half a period.

    An LED sends data when its clock falls, and the next one reads it when the clock rises.
    The time between the two is as short as all links before can have made it.
    """
    left = 0.5 / hertz
    setups: list[float] = []
    for link in LINKS:
        data, clock = (lines[net] for net in led_link(*link))
        arrives = max(
            max(result["result_high"], result["result_low"]) for result in run_all(data)
        )
        rises = min(result["result_left_low"] for result in run_all(clock))
        setups.append(left + rises - arrives)
        left -= pulse_loss_seconds(clock)
    return setups, left


def test_the_clock_of_the_firmware_survives_all_links(
    lines: dict[BoardNet, FastLine],
) -> None:
    assert len(lines) == 2 * 63
    _, last_pulse = chain_seconds(lines, FIRMWARE_HZ)
    assert last_pulse > LAST_PULSE_SECONDS


def test_data_reaches_every_led_before_its_clock(
    lines: dict[BoardNet, FastLine],
) -> None:
    setups, _ = chain_seconds(lines, FIRMWARE_HZ)
    assert len(setups) == 63
    assert min(setups) > SETUP_SECONDS


def test_the_clock_that_the_first_led_could_take_is_too_fast_for_the_chain(
    lines: dict[BoardNet, FastLine],
) -> None:
    setups, last_pulse = chain_seconds(lines, CLOCK_HZ_MAX)
    assert last_pulse < LAST_PULSE_SECONDS
    assert min(setups) < SETUP_SECONDS


def test_a_wrong_resistor_at_a_turn_is_noticed(routes: dict[str, NetRoute]) -> None:
    """The board has 1 kohm in the same package. A bit does not get through it in time."""
    board = Board()
    object.__setattr__(board.led_turn_terminations["G1"], "resistance_ohms", 1000.0)
    line = led_links(board, routes)[BoardNet("LED_DATA_G1_TO_F1")]
    with pytest.raises(ValueError, match="result_pulse below"):
        run_all(line)


def test_a_link_of_250_millimetres_rings_back(
    lines: dict[BoardNet, FastLine],
) -> None:
    line = lines[BoardNet("LED_DATA_H1_TO_H2")]
    longer = replace(line, lines=(track(250.0, 0.31),))
    with pytest.raises(ValueError, match="result_(high|low)_again above"):
        run_all(longer)
