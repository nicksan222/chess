"""An I2C line that a chip pulls low stays low for every chip before one counts the ringing.

The trees of both buses are read from the routed board and simulated in ngspice, with every
chip that can pull a line in its turn. How hard and how fast a chip pulls at most is
assumed. The touch bus ends at its resistors beside the ribbon: they are larger than the
impedance of the track, so what the screen pulls through them does not ring.
"""

from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

import pcbnew
import pytest

from pcb.board.copper_checks import PIN_PF
from pcb.board.nets import BoardNet
from pcb.board.power.contract import resistance
from pcb.board.power.spread import Spread
from pcb.board.signals.bus_edges import (
    END_SECONDS,
    STRONG_PULLS,
    SUPPLY_VOLTS,
    WEAK_PULLS,
    BusInput,
    BusLine,
    Pull,
    falling_programs,
)
from pcb.board.signals.clock_edges import PI_5_STRONG_OUTPUT, PI_INPUT
from pcb.board.signals.levels.raspberry_pi import PI_BUS_PULL_UP
from pcb.harness.base.spice.render.program import run_program
from pcb.harness.checks.pcbnew.net_routes import NetRoute, RoutedTrack, net_routes
from shared.electronics.references import ComponentReference as Ref

PI = "J1"
# What lifts each line: the part and its resistance.
PULL_UPS: dict[BoardNet, tuple[str, Spread]] = {
    BoardNet.I2C_SDA: (PI, PI_BUS_PULL_UP),
    BoardNet.I2C_SCL: (PI, PI_BUS_PULL_UP),
    BoardNet.TOUCH_SDA: (Ref.TOUCH_SDA_PULL_UP, resistance(Ref.TOUCH_SDA_PULL_UP)),
    BoardNet.TOUCH_SCL: (Ref.TOUCH_SCL_PULL_UP, resistance(Ref.TOUCH_SCL_PULL_UP)),
}
DATA = (BoardNet.I2C_SDA, BoardNet.TOUCH_SDA)

# TCA9554, SCPS233E: an input is low below 0.3 of the supply (5.3), a chip sinks 3 mA (5.5),
# and at 400 kHz it ignores spikes of up to 50 ns on a bus of up to 400 pF (5.6). Assumed:
# the Pi and the touch controller ignore as much.
LOW_VOLTS = 0.3 * SUPPLY_VOLTS
SINK_AMPS = 3e-3
SPIKE_SECONDS = 50e-9
MOST_BUS_PF = 400.0
# The 3.3 V regulators of the Pi are taken to be within 5 %.
MOST_SUPPLY_VOLTS = 1.05 * SUPPLY_VOLTS

EVERY_LINE = pytest.mark.parametrize(
    "net", PULL_UPS, ids=[net.label for net in PULL_UPS]
)


@pytest.fixture(scope="module")
def lines(routed_file: Path) -> dict[BoardNet, BusLine]:
    routes = net_routes(pcbnew.LoadBoard(str(routed_file)), PULL_UPS)
    return {net: bus_line(net, routes[net.label]) for net in PULL_UPS}


def bus_line(net: BoardNet, route: NetRoute) -> BusLine:
    """The line with the largest pins and the strongest pull-up."""
    part, pull_up = PULL_UPS[net]
    pi = BusInput(1e12 * PI_INPUT.farads[1], PI_INPUT.low_volts)
    expander = BusInput(PIN_PF, LOW_VOLTS)
    inputs = {pin: pi if pin.reference == PI else expander for pin in route.pins}
    (lifted_at,) = (pin for pin in route.pins if pin.reference == part)
    return BusLine(route, inputs, lifted_at, pull_up.minimum)


def check_falling_edges(
    net: BoardNet,
    line: BusLine,
    pulls: Sequence[Pull] = STRONG_PULLS,
    most_seconds: float = SPIKE_SECONDS,
) -> None:
    """Only the Pi moves a clock. Data also comes from every chip that is no passive part.

    A spike starts when a chip first reads low. ``most_seconds`` counts from the start of the
    edge. It is as short as a spike, which leaves some room, unless the line falls slowly.
    """
    passive = {part for part, _ in PULL_UPS.values()} | {Ref.TOUCH_SDA_SERIES}
    for pin in line.inputs:
        if pin.reference == PI or (net in DATA and pin.reference not in passive):
            for program in falling_programs(
                line,
                pin,
                pulls,
                most_seconds=most_seconds,
                most_spike_seconds=SPIKE_SECONDS,
            ):
                run_program(program)


@EVERY_LINE
def test_a_line_is_low_for_good_before_a_chip_counts_a_spike(
    net: BoardNet, lines: dict[BoardNet, BusLine]
) -> None:
    check_falling_edges(net, lines[net])
    # A weak chip pulls the line low slowly, and a slow edge is no spike.
    check_falling_edges(net, lines[net], WEAK_PULLS, END_SECONDS)


def test_the_sensor_bus_of_a_pi_5_needs_its_slow_edge(
    lines: dict[BoardNet, BusLine],
) -> None:
    """The board relies on an edge of 3 ns there. No sheet promises it, so it is to be measured."""
    net = BoardNet.I2C_SDA
    strongest = PI_5_STRONG_OUTPUT.ohms[0]
    check_falling_edges(net, lines[net], ((strongest, 3e-9),))
    with pytest.raises(ValueError, match="ASSERTION FAILED: result_.* above 5e-08"):
        check_falling_edges(net, lines[net], ((strongest, 2e-9),))
    with pytest.raises(ValueError, match="result_.*_spike above 5e-08"):
        check_falling_edges(net, lines[net], ((strongest, 1e-9),), END_SECONDS)


@EVERY_LINE
def test_every_chip_can_carry_the_bus(
    net: BoardNet, lines: dict[BoardNet, BusLine]
) -> None:
    line = lines[net]
    assert line.picofarads < MOST_BUS_PF, f"{net.label}: {line.picofarads:.0f} pF"
    amps = MOST_SUPPLY_VOLTS / line.pull_up_ohms
    assert amps < SINK_AMPS, f"{net.label} is lifted with {1000 * amps:.2f} mA"


def test_a_long_branch_rings_too_long(lines: dict[BoardNet, BusLine]) -> None:
    """100 mm of open track at an expander add less than 4 % of what the bus may carry.

    With the strong output of a Pi 5 the line still rings for longer than its chips ignore.
    """
    line = lines[BoardNet.I2C_SDA]
    route = line.route
    (start,) = (joint for pin, joint in route.pins.items() if pin.reference == "U72")
    end = 1 + max(joint for track in route.tracks for joint in track.joints)
    branch = RoutedTrack((start, end), 100.0, 0.2)
    longer = replace(line, route=replace(route, tracks=(*route.tracks, branch)))
    assert longer.picofarads < line.picofarads + 0.04 * MOST_BUS_PF
    with pytest.raises(ValueError, match="result_.*_spike above 5e-08"):
        check_falling_edges(BoardNet.I2C_SDA, longer, most_seconds=END_SECONDS)
