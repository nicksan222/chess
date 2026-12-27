"""The routed board holds its limits for supplies, buses, clocks and planes.

The board is routed and filled once for all tests of this file. Each limit is then shown to
fail: on the same board with a tighter limit, or on a copy with some copper missing.
"""

from collections.abc import Callable, Iterable
from dataclasses import replace
from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.copper_checks import (
    FIVE_VOLT_DROP_MV,
    PI_PULL_UP,
    SENSOR_BUS_RISE_NS,
    ClockGround,
    CopperLimit,
    DropLimit,
    RiseLimit,
    WholePlanes,
    check_limits,
    clock_nets,
    copper_limits,
)
from pcb.board.nets import BoardNet
from pcb.board.placement import board_point
from pcb.board.power.contract import resistance
from pcb.board.power.efuse import current_limit_amps
from pcb.board.power.supply import FIVE_VOLT_PLANE_OHMS
from pcb.board.wiring.stitching import CLOCK_GROUND_VIAS, FIVE_VOLT_VIAS
from pcb.harness.base.pcbnew.render.fill import fill_planes
from pcb.harness.base.pcbnew.render.project import write_project
from shared.dimensions import PCB_SIZE_MM
from shared.electronics.base import ComponentReference as Ref

type Edit = Callable[[pcbnew.BOARD], Iterable[pcbnew.BOARD_ITEM]]


@pytest.fixture(scope="module")
def declaration() -> Board:
    board = Board()
    board.route()
    return board


@pytest.fixture(scope="module")
def limits(declaration: Board) -> tuple[CopperLimit, ...]:
    return copper_limits(declaration)


@pytest.fixture(scope="module")
def routed(declaration: Board, tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("routed") / "board"
    write_project(declaration, directory, "board")
    path = directory / "board.kicad_pcb"
    fill_planes(path)
    return path


def drop_limit(limits: tuple[CopperLimit, ...], name: str) -> DropLimit:
    (found,) = (
        limit
        for limit in limits
        if isinstance(limit, DropLimit) and limit.name.startswith(name)
    )
    return found


def without(routed: Path, remove: Edit) -> pcbnew.BOARD:
    """A copy of the routed board without some of its copper, filled again."""
    board = pcbnew.LoadBoard(str(routed))
    for item in tuple(remove(board)):
        board.Remove(item)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    return board


def vias_at(
    board: pcbnew.BOARD, places: Iterable[tuple[float, float]]
) -> Iterable[pcbnew.BOARD_ITEM]:
    """The vias at places of the shared contract."""
    wanted = {_on_file(*place) for place in places}
    for item in board.GetTracks():
        at = item.GetPosition()
        if isinstance(item, pcbnew.PCB_VIA) and (at.x, at.y) in wanted:
            yield item


def _on_file(x_mm: float, y_mm: float) -> tuple[int, int]:
    """A place of the shared contract as KiCad counts it, from the rear left corner."""
    at = board_point(x_mm, y_mm)
    return (
        pcbnew.FromMM(PCB_SIZE_MM[0] / 2 + at.x_mm),
        pcbnew.FromMM(PCB_SIZE_MM[1] / 2 - at.y_mm),
    )


def test_the_routed_board_holds_every_limit(
    limits: tuple[CopperLimit, ...], routed: Path
) -> None:
    assert len(check_limits(limits, routed)) == len(limits)


def test_every_supply_beyond_its_limit_is_reported(
    limits: tuple[CopperLimit, ...], routed: Path
) -> None:
    drops = [limit for limit in limits if isinstance(limit, DropLimit)]
    tight = tuple(replace(limit, most_mv=0.5) for limit in drops)
    with pytest.raises(ValueError, match="routed copper fails") as failure:
        check_limits((*tight, WholePlanes()), routed)
    assert str(failure.value).count("mV of 0.5 mV allowed") == len(drops) == 5


def test_five_volts_needs_its_pour(
    limits: tuple[CopperLimit, ...], routed: Path
) -> None:
    """The plane alone passes 50 mV by a hair, but not what the voltages count with."""
    board = without(routed, lambda board: vias_at(board, FIVE_VOLT_VIAS))
    with pytest.raises(
        ValueError, match=r"\+5V from the eFuse to the Pi loses 4\d\.\d mV"
    ):
        drop_limit(limits, "+5V").check(board)


def test_the_assumed_plane_keeps_the_limit_of_the_data_sheet() -> None:
    most_amps = current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT)).maximum
    assert 1000 * FIVE_VOLT_PLANE_OHMS * most_amps < FIVE_VOLT_DROP_MV


def test_a_weak_pull_up_makes_the_sensor_bus_too_slow(routed: Path) -> None:
    board = pcbnew.LoadBoard(str(routed))
    for net in (BoardNet.I2C_SDA, BoardNet.I2C_SCL):
        RiseLimit(net, PI_PULL_UP, SENSOR_BUS_RISE_NS).check(board)
        # The touch bus has 10 kohm. On the sensor bus they would not do.
        weak = RiseLimit(net, resistance(Ref.TOUCH_SDA_PULL_UP), SENSOR_BUS_RISE_NS)
        with pytest.raises(ValueError, match=f"{net.label} rises in 1"):
            weak.check(board)


def test_every_link_of_the_led_clock_is_checked() -> None:
    # Two nets on the way to the screen, four to the first LED and 63 between the LEDs.
    assert len(clock_nets()) == 2 + 4 + 63


@pytest.mark.parametrize("place", CLOCK_GROUND_VIAS)
def test_every_ground_via_of_a_clock_is_needed(
    routed: Path, place: tuple[float, float]
) -> None:
    board = without(routed, lambda board: vias_at(board, (place,)))
    with pytest.raises(ValueError, match="changes layer at .* no GND via"):
        ClockGround(clock_nets()).check(board)


def _cut_through_ground(board: pcbnew.BOARD) -> None:
    """A track of another net across the whole ground plane on In1."""
    cut = pcbnew.PCB_TRACK(board)
    cut.SetLayer(pcbnew.In1_Cu)
    cut.SetWidth(pcbnew.FromMM(0.5))
    cut.SetStart(pcbnew.VECTOR2I(*_on_file(-159.4, 0)))
    cut.SetEnd(pcbnew.VECTOR2I(*_on_file(159.4, 0)))
    net = board.FindNet(BoardNet.VBUS.label)
    assert net is not None
    cut.SetNet(net)
    board.Add(cut)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def test_a_cut_ground_plane_is_found(routed: Path) -> None:
    board = pcbnew.LoadBoard(str(routed))
    WholePlanes().check(board)
    _cut_through_ground(board)
    with pytest.raises(ValueError, match="GND plane on inner_1 is in 2 pieces"):
        WholePlanes().check(board)
    with pytest.raises(ValueError, match="LED_CLOCK_.* the ground under it is cut"):
        ClockGround(clock_nets()).check(board)
