"""The routed board holds its limits for supplies, buses, clocks and planes.

The board is routed and filled once for all tests (`conftest.py`). Each limit is then shown to
fail: on the same board with a tighter limit, or on a copy with some copper missing.

The tests look at the supplies in coarser cells than the generation, which judges the same
limits on the same board. This finds up to a tenth less drop in a quarter of the time.
"""

from collections.abc import Callable, Iterable
from dataclasses import replace
from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.copper_checks import (
    FINEST_PLANE_GAP_MM,
    FIVE_VOLT_DROP_MV,
    PI_PULL_UP,
    SENSOR_BUS_RISE_NS,
    SUPPLIES,
    ClockGround,
    CopperLimit,
    DropLimit,
    PlaneGaps,
    RiseLimit,
    SignalGround,
    WholePlanes,
    check_limits,
    clock_nets,
    copper_limits,
    other_signals,
)
from pcb.board.nets import BoardNet
from pcb.board.placement import board_point
from pcb.board.power.contract import resistance
from pcb.board.power.efuse import current_limit_amps
from pcb.board.power.supply import FIVE_VOLT_PLANE_OHMS
from pcb.board.wiring.stitching import CLOCK_GROUND_VIAS, FIVE_VOLT_VIAS
from shared.dimensions import PCB_SIZE_MM
from shared.electronics.references import ComponentReference as Ref

TEST_CELL_MM = 1.0

type Edit = Callable[[pcbnew.BOARD], Iterable[pcbnew.BOARD_ITEM]]


@pytest.fixture(scope="module")
def limits(routed_board: Board) -> tuple[CopperLimit, ...]:
    return tuple(
        replace(limit, cell_mm=TEST_CELL_MM) if isinstance(limit, DropLimit) else limit
        for limit in copper_limits(routed_board)
    )


def drop_limit(limits: tuple[CopperLimit, ...], name: str) -> DropLimit:
    (found,) = (
        limit
        for limit in limits
        if isinstance(limit, DropLimit) and limit.name.startswith(name)
    )
    return found


def without(routed_file: Path, remove: Edit) -> pcbnew.BOARD:
    """A copy of the routed board without some of its copper, filled again."""
    board = pcbnew.LoadBoard(str(routed_file))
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
    limits: tuple[CopperLimit, ...], routed_file: Path
) -> None:
    assert len(check_limits(limits, routed_file)) == len(limits)


def test_every_supply_beyond_its_limit_is_reported(
    limits: tuple[CopperLimit, ...], routed_file: Path
) -> None:
    drops = [limit for limit in limits if isinstance(limit, DropLimit)]
    tight = tuple(replace(limit, most_mv=0.5) for limit in drops)
    with pytest.raises(ValueError, match="routed copper fails") as failure:
        check_limits((*tight, WholePlanes()), routed_file)
    assert str(failure.value).count("mV of 0.5 mV allowed") == len(drops) == 6


def test_no_supply_loses_much_less_than_the_voltages_count_with(
    limits: tuple[CopperLimit, ...], routed_file: Path
) -> None:
    """A leg that is left out of a sum would only make the board look better.

    The least part of any sum is a fifth of it. +3V3 is the one limit that the voltages
    do not use.
    """
    counted = [
        replace(limit, most_mv=0.8 * limit.most_mv)
        for limit in limits
        if isinstance(limit, DropLimit) and not limit.name.startswith("+3V3")
    ]
    with pytest.raises(ValueError, match="routed copper fails") as failure:
        check_limits(tuple(counted), routed_file)
    assert str(failure.value).count("mV allowed") == len(counted) == 5


def test_five_volts_needs_its_pour(
    limits: tuple[CopperLimit, ...], routed_file: Path
) -> None:
    """The plane alone passes 50 mV, but not what the voltages count with."""
    board = without(routed_file, lambda board: vias_at(board, FIVE_VOLT_VIAS))
    with pytest.raises(
        ValueError, match=r"\+5V from the eFuse to the Pi loses 3\d\.\d mV"
    ):
        drop_limit(limits, "+5V").check(board)


def test_the_pi_lowers_the_leds_through_the_copper_they_share(
    limits: tuple[CopperLimit, ...], routed_file: Path
) -> None:
    """More than a third of what its own way loses, and never seen by the LEDs' own legs."""
    board = pcbnew.LoadBoard(str(routed_file))
    shared = drop_limit(limits, "the way that the Pi shares")
    assert all(leg.at for leg in shared.legs)
    alone = replace(shared, legs=tuple(replace(leg, at=()) for leg in shared.legs))
    with pytest.raises(ValueError, match=r"loses 4\d\.\d mV of 17\.\d mV allowed"):
        alone.check(board)
    assert " loses 1" in shared.check(board)


def test_the_assumed_plane_keeps_the_limit_of_the_data_sheet() -> None:
    most_amps = current_limit_amps(resistance(Ref.EFUSE_CURRENT_LIMIT)).maximum
    assert 1000 * FIVE_VOLT_PLANE_OHMS * most_amps < FIVE_VOLT_DROP_MV


def test_a_weak_pull_up_makes_the_sensor_bus_too_slow(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    for net in (BoardNet.I2C_SDA, BoardNet.I2C_SCL):
        RiseLimit(net, PI_PULL_UP, SENSOR_BUS_RISE_NS).check(board)
        # The touch bus has 10 kohm. On the sensor bus they would not do.
        weak = RiseLimit(net, resistance(Ref.TOUCH_SDA_PULL_UP), SENSOR_BUS_RISE_NS)
        with pytest.raises(ValueError, match=f"{net.label} rises in 1"):
            weak.check(board)


def test_every_link_of_the_led_clock_is_checked() -> None:
    # Two nets on the way to the screen, four to the first LED and 63 between the LEDs.
    assert len(clock_nets()) == 2 + 4 + 63


def test_every_ground_via_of_a_clock_is_needed(routed_file: Path) -> None:
    board = without(routed_file, lambda board: vias_at(board, CLOCK_GROUND_VIAS))
    with pytest.raises(ValueError, match="clock return is broken") as failure:
        ClockGround(clock_nets()).check(board)
    problems = str(failure.value).split("; ")
    assert len(problems) == len(CLOCK_GROUND_VIAS)
    assert all("no GND via within 2.0 mm" in problem for problem in problems)


def _cut_through_ground(
    board: pcbnew.BOARD, layer: int = pcbnew.In1_Cu, reach_mm: float = 159.4
) -> None:
    """A track of another net across a ground plane, from edge to edge or shorter."""
    cut = pcbnew.PCB_TRACK(board)
    cut.SetLayer(layer)
    cut.SetWidth(pcbnew.FromMM(0.5))
    cut.SetStart(pcbnew.VECTOR2I(*_on_file(-reach_mm, 0)))
    cut.SetEnd(pcbnew.VECTOR2I(*_on_file(reach_mm, 0)))
    net = board.FindNet(BoardNet.VBUS.label)
    assert net is not None
    cut.SetNet(net)
    board.Add(cut)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


def test_a_cut_ground_plane_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    WholePlanes().check(board)
    _cut_through_ground(board)
    with pytest.raises(ValueError, match="GND plane on inner_1 is in 2 pieces"):
        WholePlanes().check(board)
    with pytest.raises(ValueError, match="LED_CLOCK_.* the ground under it is cut"):
        ClockGround(clock_nets()).check(board)


def test_a_slot_under_slow_signals_is_found(routed_file: Path) -> None:
    """In4 lies beside the sensor bus. The plane stays in one piece round the slot."""
    board = pcbnew.LoadBoard(str(routed_file))
    _cut_through_ground(board, pcbnew.In4_Cu, reach_mm=150.0)
    WholePlanes().check(board)
    with pytest.raises(ValueError, match="I2C_SDA on B.Cu .* the ground under it"):
        SignalGround((BoardNet.I2C_SDA,)).check(board)


def test_every_net_is_a_supply_a_clock_or_another_signal() -> None:
    assert len(SUPPLIES) + len(clock_nets()) + len(other_signals()) == len(BoardNet)
    assert not set(clock_nets()) & set(SUPPLIES)


def test_planes_that_leave_out_the_webs_of_the_header_are_found(
    routed_file: Path,
) -> None:
    """0.24 mm of plane lies between two pins of the Pi's header. KiCad's own least width of
    0.25 mm cuts it, and leaves slits of a few hundredths in all four inner layers."""
    board = pcbnew.LoadBoard(str(routed_file))
    for zone in board.Zones():
        zone.SetMinThickness(pcbnew.FromMM(0.25))
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    with pytest.raises(ValueError, match="has a gap under 0.15 mm") as failure:
        PlaneGaps(FINEST_PLANE_GAP_MM).check(board)
    found = str(failure.value)
    assert all(f"on inner_{layer} has a gap" in found for layer in (1, 2, 3, 4))
