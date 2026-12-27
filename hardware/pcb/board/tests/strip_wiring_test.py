"""The strip's declared copper is the committed track plan, track by track.

The plan was checked by hand against the parts, openings and screws (`shared.dimensions`
repeats that check). Copper that is moved here without the plan would escape it.
"""

from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from itertools import pairwise
from math import dist
from pathlib import Path

import pytest

from pcb.board.clock_edges import (
    DISPLAY_TRACK_MM,
    LED_BUFFER_TRACK_MM,
    TRACK_WIDTH_MM,
)
from pcb.board.nets import BoardNet
from pcb.board.wiring.copper import STRIP_COPPER
from pcb.board.wiring.strip import strip_copper
from pcb.harness import CopperLayer, CopperPath, Point, RouteStage
from shared import dimensions
from shared.dimensions.track_plan import read_track_plan

PLAN_FILE = (
    Path(__file__).parents[4]
    / "docs/superpowers/specs/2026-12-24-final-hardware-strip-tracks.csv"
)

# Net, place and width of a track in either direction, or of a via.
type Copper = tuple[str, str, frozenset[tuple[float, float]], float]


def _place(x_mm: float, y_mm: float) -> tuple[float, float]:
    """Board coordinates to the micrometre, far below any manufacturing tolerance."""
    return round(x_mm, 3), round(y_mm, 3)


def _on_playing_area(point: Point) -> tuple[float, float]:
    """The harness measures from the centre of the PCB, the plan from the squares."""
    return _place(point.x_mm, point.y_mm + dimensions.PCB_CENTER_OFFSET_Y_MM)


def planned() -> Counter[Copper]:
    layers: dict[tuple[bool, ...], str] = {
        (False,): "top",
        (True,): "bottom",
        (False, True): "via",
    }
    return Counter(
        (
            item.net,
            layers[item.sides],
            frozenset({_place(*item.start), _place(*item.end)}),
            item.width_mm,
        )
        for item in read_track_plan(PLAN_FILE.read_text(encoding="utf-8"))
    )


def _waypoints(path: CopperPath) -> list[Point]:
    waypoints = [point for point in path.points if isinstance(point, Point)]
    assert len(waypoints) == len(path.points), "the plan knows no pins"
    return waypoints


def declared(stage: RouteStage) -> Counter[Copper]:
    copper = Counter[Copper]()
    for path in stage.paths:
        for ends in pairwise(map(_on_playing_area, _waypoints(path))):
            copper[
                path.net.label, path.layer.value, frozenset(ends), path.width_mm
            ] += 1
    for via in stage.vias:
        at = frozenset({_on_playing_area(via.center)})
        copper[via.net.label, "via", at, via.diameter_mm] += 1
    return copper


def test_the_plan_covers_the_whole_strip() -> None:
    plan = planned()
    assert len({net for net, *_ in plan}) == 23
    assert sum(count for (_, kind, *_), count in plan.items() if kind == "via") == 44
    assert plan.total() == 105 + 44


def test_every_planned_track_and_via_is_declared() -> None:
    assert not planned() - declared(strip_copper())


def test_every_declared_track_and_via_is_planned() -> None:
    assert not declared(strip_copper()) - planned()


def _moved_track(stage: RouteStage) -> RouteStage:
    first, *others = stage.paths
    start, *rest = first.points
    assert isinstance(start, Point)
    moved = replace(first, points=(Point(start.x_mm + 0.01, start.y_mm), *rest))
    return replace(stage, paths=(moved, *others))


def _track_on_the_other_side(stage: RouteStage) -> RouteStage:
    first, *others = stage.paths
    sides = {CopperLayer.TOP: CopperLayer.BOTTOM, CopperLayer.BOTTOM: CopperLayer.TOP}
    return replace(stage, paths=(replace(first, layer=sides[first.layer]), *others))


def _wider_track(stage: RouteStage) -> RouteStage:
    first, *others = stage.paths
    return replace(stage, paths=(replace(first, width_mm=0.31), *others))


def _via_on_another_net(stage: RouteStage) -> RouteStage:
    first, *others = stage.vias
    other = next(via.net for via in others if via.net is not first.net)
    return replace(stage, vias=(replace(first, net=other), *others))


def _missing_via(stage: RouteStage) -> RouteStage:
    return replace(stage, vias=stage.vias[1:])


@pytest.mark.parametrize(
    "change",
    [
        _moved_track,
        _track_on_the_other_side,
        _wider_track,
        _via_on_another_net,
        _missing_via,
    ],
)
def test_changed_copper_no_longer_matches_the_plan(
    change: Callable[[RouteStage], RouteStage],
) -> None:
    assert planned() - declared(change(strip_copper()))


def _track_twice(stage: RouteStage) -> RouteStage:
    return replace(stage, paths=(*stage.paths, stage.paths[0]))


def _via_twice(stage: RouteStage) -> RouteStage:
    return replace(stage, vias=(*stage.vias, stage.vias[0]))


@pytest.mark.parametrize("change", [_moved_track, _track_twice, _via_twice])
def test_copper_without_a_plan_is_found(
    change: Callable[[RouteStage], RouteStage],
) -> None:
    assert declared(change(strip_copper())) - planned()


# The longest tracks for which `clock_edges_test` has shown clean edges.
CLOCK_TRACKS_MM = {
    BoardNet.LCD_SCLK_R: DISPLAY_TRACK_MM,
    BoardNet.LCD_MOSI_R: DISPLAY_TRACK_MM,
    BoardNet.LED_CLK_R: LED_BUFFER_TRACK_MM - 20.0,
    BoardNet.LED_DATA_R: LED_BUFFER_TRACK_MM - 20.0,
}


def too_long(stage: RouteStage) -> set[BoardNet]:
    lengths = {
        net: sum(
            dist((start.x_mm, start.y_mm), (end.x_mm, end.y_mm))
            for path in stage.paths
            if path.net is net
            for start, end in pairwise(_waypoints(path))
        )
        for net in CLOCK_TRACKS_MM
    }
    assert all(lengths.values()), "a fast line has no copper"
    return {net for net, length in lengths.items() if length > CLOCK_TRACKS_MM[net]}


def test_the_fast_lines_are_no_longer_than_simulated() -> None:
    copper = strip_copper()
    assert not too_long(copper)
    assert STRIP_COPPER.track_mm == TRACK_WIDTH_MM
    detour = next(path for path in copper.paths if path.net is BoardNet.LCD_SCLK_R)
    assert too_long(replace(copper, paths=(*copper.paths, *[detour] * 9))) == {
        BoardNet.LCD_SCLK_R
    }
