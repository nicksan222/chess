"""Outline, openings, holes and copper-free areas have the numbers of the data sheet.

Those numbers count from the centre of the playing area, 40 mm above that of the board.
"""

from pcb.board.board import Board
from pcb.board.layout import OUTLINE, screw_holes, spacer_holes
from pcb.board.placement import board_point
from pcb.harness import CopperLayer, Point, Side

BOARD = Board()


def test_size_of_the_board() -> None:
    assert (OUTLINE.width_mm, OUTLINE.height_mm) == (320, 400)
    assert BOARD.layout.thickness_mm == 1.55
    assert BOARD.layout.edge_clearance_mm == 0.5


def test_openings_for_the_screen_and_the_sockets_of_the_pi() -> None:
    edges = [
        tuple(
            round(value, 6)
            for value in (
                cutout.center.x_mm - cutout.width_mm / 2,
                cutout.center.x_mm + cutout.width_mm / 2,
                cutout.center.y_mm - cutout.height_mm / 2 - 40,
                cutout.center.y_mm + cutout.height_mm / 2 - 40,
                cutout.corner_radius_mm,
            )
        )
        for cutout in OUTLINE.cutouts
    ]
    assert edges == [
        (-46, 41, -229.1, -170.9, 1.5),
        (66, 91, -235, -180, 1.5),
    ]


def test_screws_stand_on_the_grid_and_in_the_strip() -> None:
    grid = {(x, y) for x in (-120, -40, 40, 120) for y in (-120, -40, 40, 120)}
    strip = {(-144, -200), (-62, -196), (58, -215), (110, -170)}
    holes = screw_holes()
    assert {(h.center.x_mm, h.center.y_mm - 40) for h in holes} == grid | strip
    assert {h.diameter_mm for h in holes} == {4.2}


def test_no_copper_under_a_washer() -> None:
    """The washer lies on top; it is steel and may sit off centre."""
    areas = {area.name: area for area in BOARD.layout.clear_areas()}
    for hole in screw_holes():
        area = areas[f"{hole.reference} screw head"]
        assert area.region.width_mm / 2 == 5.5
        assert area.layers == (CopperLayer.TOP,)


def test_no_copper_at_a_metal_spacer_of_the_pi() -> None:
    """A spacer touches the underside, and the head of its screw the top."""
    holes = spacer_holes()
    assert {(h.center.x_mm, h.center.y_mm - 40) for h in holes} == {
        (x, y) for x in (94, 152) for y in (-232, -209, -183)
    }
    assert {h.diameter_mm for h in holes} == {2.7}
    for hole in holes:
        assert hole.keepout_layers == (CopperLayer.TOP, CopperLayer.BOTTOM)


def test_no_copper_on_any_layer_beside_an_antenna() -> None:
    areas = {area.name: area for area in BOARD.layout.clear_areas()}
    full_size, zero = areas["Antenna 1"], areas["Antenna 2"]
    for area, middle, size in (
        (full_size, (151.5, -220.5), (17, 17)),
        (zero, (127.5, -208.5), (23, 11)),
    ):
        assert area.region.center == board_point(*middle)
        assert (area.region.width_mm, area.region.height_mm) == size
        assert all(area.covers(layer) for layer in CopperLayer)


def test_both_sides_have_the_same_alignment_marks() -> None:
    marks: dict[Side, set[Point]] = {side: set() for side in Side}
    for mark in BOARD.layout.fiducials:
        marks[mark.side].add(mark.center)
    places = {board_point(-155, -233), board_point(155, -170), board_point(-155, 155)}
    assert marks == dict.fromkeys(Side, places)
