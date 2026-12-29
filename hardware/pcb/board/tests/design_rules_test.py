"""Finer copper is allowed exactly where the data sheet and the packages need it."""

from collections import defaultdict
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.design_rules import (
    BUS_TRACK_MM,
    SCREEN_CLOCK_TRACK_MM,
    design_rules,
    strip_rules,
)
from pcb.board.tests.reading import placed_parts
from pcb.board.wiring.copper import STRIP_COPPER
from pcb.board.wiring.sensing import bus_copper
from pcb.board.wiring.strip import CONTACT_COPPER, strip_copper
from pcb.harness import Placement, Point
from pcb.harness.base.pcbnew.design_rules import RuleArea
from pcb.harness.checks.pcbnew.net_copper import net_tracks
from shared.dimensions import PCB_SIZE_MM

BOARD = Board()
AREAS = {area.name: area for area in BOARD.design_rules.areas}


def reaches_out(area: RuleArea, point: Point, half_width_mm: float) -> bool:
    left, bottom, right, top = area.area
    return not (
        left + half_width_mm <= point.x_mm <= right - half_width_mm
        and bottom + half_width_mm <= point.y_mm <= top - half_width_mm
    )


def test_the_strip_has_its_own_sizes() -> None:
    strip = AREAS["Strip"]
    assert (strip.track_width_mm, strip.clearance_mm) == (0.127, 0.20)
    assert (strip.via_diameter_mm, strip.via_drill_mm) == (0.6, 0.3)


def test_only_the_tracks_of_the_bus_are_finer_below_the_squares() -> None:
    areas = [area for name, area in AREAS.items() if name.startswith("Bus")]
    sizes = {
        (
            area.track_width_mm,
            area.clearance_mm,
            area.via_diameter_mm,
            area.via_drill_mm,
        )
        for area in areas
    }
    assert sizes == {(0.15, 0.30, 0.9, 0.4)}
    segments = [
        pair
        for path in bus_copper(BOARD).paths
        if path.width_mm == BUS_TRACK_MM
        for pair in pairwise(path.points)
    ]
    assert segments
    for pair in segments:
        ends = [point for point in pair if isinstance(point, Point)]
        assert any(
            not any(reaches_out(area, end, BUS_TRACK_MM / 2) for end in ends)
            for area in areas
        )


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
    """The display connector stands in the strip, and its area has the finest gap and via of
    the board."""
    finest = BOARD.design_rules.areas[-1]
    assert finest.clearance_mm == min(area.clearance_mm for area in AREAS.values())
    assert finest.via_diameter_mm == min(
        area.via_diameter_mm for area in AREAS.values()
    )
    assert finest.track_width_mm == CONTACT_COPPER.track_mm < STRIP_COPPER.track_mm


def test_an_area_cannot_ask_for_more_than_the_factory_can_make() -> None:
    finest = BOARD.design_rules.areas[-1]
    too_fine = replace(finest, clearance_mm=finest.clearance_mm / 2)
    with pytest.raises(ValueError, match="process floors"):
        replace(BOARD.design_rules, areas=(too_fine,))


def fine_tracks(board: pcbnew.BOARD) -> dict[float, set[str]]:
    """The nets by width of all tracks finer than usual, but for those between the contacts of
    the display connector.

    KiCad allows the finest track to every net of the strip, so only this keeps the others
    wider.
    """
    contacts = AREAS["Display connector"]
    found: defaultdict[float, set[str]] = defaultdict(set)
    for track in board.GetTracks():
        width_mm = pcbnew.ToMM(track.GetWidth())
        if isinstance(track, pcbnew.PCB_VIA) or width_mm >= STRIP_COPPER.track_mm:
            continue
        ends = (kicad_point(track.GetStart()), kicad_point(track.GetEnd()))
        if any(reaches_out(contacts, end, width_mm / 2) for end in ends):
            found[width_mm].add(track.GetNetname())
    return found


def kicad_point(place: pcbnew.VECTOR2I) -> Point:
    """KiCad measures from the rear left corner of the board, and towards the front."""
    return Point(
        pcbnew.ToMM(place.x) - PCB_SIZE_MM[0] / 2,
        PCB_SIZE_MM[1] / 2 - pcbnew.ToMM(place.y),
    )


FINE_TRACKS = {
    SCREEN_CLOCK_TRACK_MM: {"LCD_SCLK_R", "LCD_MOSI_R"},
    BUS_TRACK_MM: {"I2C_SDA", "I2C_SCL"},
}


def test_only_four_lines_are_finer_than_the_others(routed_file: Path) -> None:
    assert fine_tracks(pcbnew.LoadBoard(str(routed_file))) == FINE_TRACKS


def test_a_fine_supply_track_is_noticed(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    track = next(
        track
        for track in net_tracks(board, "VBUS")
        if not isinstance(track, pcbnew.PCB_VIA)
    )
    track.SetWidth(pcbnew.FromMM(SCREEN_CLOCK_TRACK_MM))
    assert "VBUS" in fine_tracks(board)[SCREEN_CLOCK_TRACK_MM]


def test_no_part_of_the_strip_stands_outside_its_rules() -> None:
    strip = AREAS["Strip"]
    names = set(BOARD.strip_parts)
    parts = [part for part in placed_parts(BOARD) if part.reference in names]
    assert parts
    for part in parts:
        middle = Point(part.placement.x_mm, part.placement.y_mm)
        assert not reaches_out(strip, middle, 0)
