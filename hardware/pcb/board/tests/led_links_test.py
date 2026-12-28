"""Every link between two LEDs passes each edge on once, and clock pulses survive all 63.

Simulated in ngspice with the lengths and widths of the routed board. The strength of an
LED's output is an assumption, see `led_links.py`; no sheet states it.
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
from shared.tests.test_firmware_leds import LEDS, firmware_constant

FIRMWARE_HZ = firmware_constant((LEDS / "chain.rs").read_text(), "SPI_HERTZ")
# SK9822-A Rev 01, page 5: a clock pulse is 17 ns long, and data is there 10 ns before.
LAST_PULSE_SECONDS = 17e-9
SETUP_SECONDS = 10e-9
# A link comes to rest within any half period, so the clock does not change what it loses.
# A faster one than that of the firmware takes less time to simulate.
SIMULATED_HZ = 10e6


@pytest.fixture(scope="module")
def routes(routed_file: Path) -> dict[str, NetRoute]:
    return net_routes(pcbnew.LoadBoard(str(routed_file)), led_link_nets())


@pytest.fixture(scope="module")
def lines(routes: dict[str, NetRoute], routed_board: Board) -> dict[BoardNet, FastLine]:
    return led_links(routed_board, routes)


@cache
def run_all(line: FastLine) -> tuple[dict[str, float], ...]:
    results = tuple(map(run_program, edge_programs(line, SIMULATED_HZ)))
    assert len(results) == 8
    return results


def pulse_loss_seconds(line: FastLine) -> float:
    """How much shorter the next LED sees a pulse, at most."""
    shortest = min(result["result_pulse"] for result in run_all(line))
    return 0.5 / SIMULATED_HZ - shortest


def loss_allowed_seconds(hertz: float) -> float:
    """The last LED needs a whole pulse, and the 63 links share the rest evenly."""
    return (0.5 / hertz - LAST_PULSE_SECONDS) / 63


def test_the_clock_of_the_firmware_survives_every_link(
    lines: dict[BoardNet, FastLine],
) -> None:
    assert len(lines) == 2 * 63
    losses = {line: pulse_loss_seconds(line) for line in set(lines.values())}
    for net, line in lines.items():
        assert losses[line] < loss_allowed_seconds(FIRMWARE_HZ), net.label
        # Up to the first LED 10 MHz would do, but not from LED to LED.
        assert losses[line] > loss_allowed_seconds(10e6), net.label


def test_data_reaches_every_led_before_its_clock(
    lines: dict[BoardNet, FastLine],
) -> None:
    """An LED sends data when its clock falls. The next one reads when it rises."""
    results = {line: run_all(line) for line in set(lines.values())}
    for link in LINKS:
        data, clock = (results[lines[net]] for net in led_link(*link))
        latest_data = max(result["result_latest"] for result in data)
        earliest_clock = min(result["result_earliest"] for result in clock)
        setup = 0.5 / FIRMWARE_HZ + earliest_clock - latest_data
        assert setup > SETUP_SECONDS, link


def test_a_wrong_resistor_at_a_turn_is_noticed(routes: dict[str, NetRoute]) -> None:
    board = Board()
    object.__setattr__(board.led_turn_terminations["G1"], "resistance_ohms", 1000.0)
    line = led_links(board, routes)[BoardNet("LED_DATA_G1_TO_F1")]
    assert pulse_loss_seconds(line) > loss_allowed_seconds(FIRMWARE_HZ)


def test_a_link_of_100_millimetres_rings_back(
    lines: dict[BoardNet, FastLine],
) -> None:
    line = lines[BoardNet("LED_DATA_H1_TO_H2")]
    longer = replace(line, lines=(track(100.0, 0.31),))
    with pytest.raises(ValueError, match="result_(high_dip below|low_bump above)"):
        run_all(longer)
