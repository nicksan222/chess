"""Finer copper is allowed exactly where the data sheet and the packages need it."""

from dataclasses import replace
from itertools import pairwise

import pytest

from pcb.board.board import Board
from pcb.board.design_rules import design_rules, strip_rules
from pcb.board.tests.reading import placed_parts
from pcb.board.wiring.copper import STRIP_COPPER
from pcb.board.wiring.strip import CONTACT_COPPER, strip_copper
from pcb.harness import Placement, Point
from pcb.harness.base.pcbnew.design_rules import RuleArea

BOARD = Board()
AREAS = {area.name: area for area in BOARD.design_rules.areas}


def reaches_out(area: RuleArea, point: Point, half_width_mm: float) -> bool:
    left, bottom, right, top = area.area
    return not (
        left + half_width_mm <= point.x_mm <= right - half_width_mm
        and bottom + half_width_mm <= point.y_mm <= top - half_width_mm
    )


def test_the_strip_has_the_rules_of_the_data_sheet() -> None:
    strip = AREAS["Strip"]
    assert (strip.track_width_mm, strip.clearance_mm) == (0.20, 0.20)
    assert (strip.via_diameter_mm, strip.via_drill_mm) == (0.6, 0.3)


def test_all_planned_copper_of_the_strip_lies_in_its_area() -> None:
    copper = strip_copper()
    ends = [
        (point, path.width_mm / 2)
        for path in copper.paths
        for pair in pairwise(path.points)
        for point in pair
        if isinstance(point, Point)
    ]
    ends.extend((via.center, via.diameter_mm / 2) for via in copper.vias)
    assert not [end for end in ends if reaches_out(strip_rules(), *end)]


def test_no_square_has_the_rules_of_the_strip() -> None:
    strip = AREAS["Strip"]
    for part in (*BOARD.leds.values(), *BOARD.sensing_components):
        middle = Point(part.placement.x_mm, part.placement.y_mm)
        assert reaches_out(strip, middle, -5)


@pytest.mark.parametrize("bank", BOARD.sensor_banks)
def test_every_expander_stands_in_an_area_of_its_own(bank: str) -> None:
    expander, area = BOARD.sensor_banks[bank], AREAS[f"Expander {bank}"]
    pattern = expander.definition.land_pattern
    assert pattern is not None
    for pad in pattern.pads:
        at = expander.local_point(pad.center.x_mm, pad.center.y_mm)
        assert not reaches_out(area, at, pad.width_mm / 2)


def test_the_area_of_an_expander_follows_its_place() -> None:
    board = Board()
    bank, expander = next(iter(board.sensor_banks.items()))
    at = expander.placement
    object.__setattr__(expander, "placement", Placement(at.x_mm + 3, at.y_mm))
    moved = next(a for a in design_rules(board).areas if a.name == f"Expander {bank}")
    assert moved.area[0] == AREAS[f"Expander {bank}"].area[0] + 3


def test_the_finest_area_comes_last_so_that_it_holds() -> None:
    """The display connector stands in the strip, whose rules are coarser."""
    finest = BOARD.design_rules.areas[-1]
    assert finest.clearance_mm == min(area.clearance_mm for area in AREAS.values())
    assert finest.track_width_mm == CONTACT_COPPER.track_mm < STRIP_COPPER.track_mm


def test_an_area_cannot_ask_for_more_than_the_factory_can_make() -> None:
    finest = BOARD.design_rules.areas[-1]
    too_fine = replace(finest, clearance_mm=finest.clearance_mm / 2)
    with pytest.raises(ValueError, match="process floors"):
        replace(BOARD.design_rules, areas=(too_fine,))


def test_no_part_of_the_strip_stands_outside_its_rules() -> None:
    strip = AREAS["Strip"]
    names = set(BOARD.strip_parts)
    parts = [part for part in placed_parts(BOARD) if part.reference in names]
    assert parts
    for part in parts:
        middle = Point(part.placement.x_mm, part.placement.y_mm)
        assert not reaches_out(strip, middle, 0)
