"""What the contract says about the plate at one place, without looking at the mesh.

The tests compare this description with the generated mesh. It repeats the rules of the
design on purpose and shares no code with the generator, so both must be wrong in the same
way before a fault goes unseen.
"""

from __future__ import annotations

from collections.abc import Iterator
from functools import cache
from math import floor, hypot

from shared import dimensions as d
from shared.dimensions import Rect, Shape
from shared.dimensions.shapes import Point, Span
from shared.squares import BoardSquare

UNDERSIDE = d.CASE_HEIGHT_MM - d.TILE_PLATE_THICKNESS_MM
TOP = d.CASE_HEIGHT_MM
COLOUR_CHANGE = TOP - d.TILE_PLATE_LIGHT_SKIN_MM

# The odd step keeps the samples off the 40 mm grid; small features get samples of their own.
_STEP_MM = 1.87
# Samples this close to an edge are left out: arcs are drawn with short straight chords.
_EDGE_MM = 0.02


def expected_section(x: float, y: float) -> tuple[Span, ...]:
    """Height ranges of solid plate over one place: none in an opening, else one."""
    place = (x, y)
    screw, square = _screw_near(place), square_at(x, y)
    if (
        _in_screen_opening(x, y)
        or (screw and _in_slot(place, screw, d.TILE_PLATE_SCREW_SLOT_MM))
        or (
            square
            and _in_box(place, square.led_position_mm, d.TILE_PLATE_LED_WINDOW_MM[0])
        )
    ):
        return ()
    return ((_bottom(place, square), _top(place, square, screw)),)


def _top(place: Point, square: BoardSquare | None, screw: Point | None) -> float:
    if screw and _in_slot(place, screw, d.TILE_PLATE_SCREW_RECESS_MM):
        return TOP - d.TILE_PLATE_SCREW_RECESS_MM[2]
    if on_groove(*place) or (screw and _in_recess_mouth(place, screw)):
        return TOP - d.TILE_PLATE_GROOVE_DEPTH_MM
    if square is None:
        return TOP
    surface = COLOUR_CHANGE if square.is_dark else TOP
    in_ring = _in_box(
        place, square.centre_mm, d.TILE_PLATE_PIECE_SEAT_SIDE_MM
    ) and not _in_box(place, square.centre_mm, d.TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM)
    return surface - (d.TILE_PLATE_PIECE_SEAT_DEPTH_MM if in_ring else 0.0)


def _bottom(place: Point, square: BoardSquare | None) -> float:
    if square and _in_box(place, square.led_position_mm, d.TILE_PLATE_LED_POCKET_MM[0]):
        return UNDERSIDE + d.TILE_PLATE_LED_POCKET_MM[2]
    if in_rect(place, d.TILE_PLATE_PI_RELIEF_MM):
        return UNDERSIDE + d.TILE_PLATE_PI_RELIEF_DEPTH_MM
    return UNDERSIDE + screen_pocket_depth(place)


def screen_pocket_depth(place: Point) -> float:
    """How far the plate is hollowed over an end of the screen; the deeper pocket counts."""
    depths = (
        depth for shape, depth in d.TILE_PLATE_SCREEN_POCKETS_MM if _in(place, shape)
    )
    return max(depths, default=0.0)


def _in(place: Point, shape: Shape) -> bool:
    if isinstance(shape, Rect):
        return in_rect(place, shape)
    return hypot(place[0] - shape.x, place[1] - shape.y) < shape.radius


def _screw_near(place: Point) -> Point | None:
    """The only screw whose recess can reach a place."""
    reach = d.TILE_PLATE_SCREW_RECESS_MM[1]
    return next(
        (
            screw
            for screw in d.TILE_PLATE_SCREW_POSITIONS_MM
            if abs(place[0] - screw[0]) < reach and abs(place[1] - screw[1]) < reach
        ),
        None,
    )


def square_at(x: float, y: float) -> BoardSquare | None:
    """The square around a place, grooves included."""
    return _squares_by_place().get(_grid_place(x, y))


@cache
def _squares_by_place() -> dict[tuple[int, int], BoardSquare]:
    return {_grid_place(*square.centre_mm): square for square in d.BOARD_SQUARES}


def _grid_place(x: float, y: float) -> tuple[int, int]:
    return (floor(x / d.SQUARE_SIZE_MM), floor(y / d.SQUARE_SIZE_MM))


def on_groove(x: float, y: float) -> bool:
    """On one of the nine lines each way, which end at the outermost ones."""
    half = d.TILE_PLATE_GROOVE_WIDTH_MM / 2.0
    if max(abs(x), abs(y)) > d.PLAYING_SPAN_MM / 2.0 + half:
        return False
    return any(
        abs(v - round(v / d.SQUARE_SIZE_MM) * d.SQUARE_SIZE_MM) < half for v in (x, y)
    )


def _in_recess_mouth(place: Point, screw: Point) -> bool:
    """Where a recess opens into the outer line, because the wall would be too thin."""
    line = d.PLAYING_SPAN_MM / 2.0 + d.TILE_PLATE_GROOVE_WIDTH_MM / 2.0
    width, length, _ = d.TILE_PLATE_SCREW_RECESS_MM
    radius, wall = width / 2.0, d.FDM_MIN_FEATURE_MM
    along = _towards_the_middle(screw)
    end = tuple(
        s + a * (length - width) / 2.0 for s, a in zip(screw, along, strict=True)
    )
    beyond = [axis for axis in (0, 1) if abs(end[axis]) > line]
    if len(beyond) != 1:
        return False  # past a corner of the playing area, far from both lines
    (out,), across = beyond, 1 - beyond[0]
    if abs(end[out]) - radius - line >= wall:
        return False
    return (
        abs(place[across] - end[across]) < (radius**2 - (radius - wall) ** 2) ** 0.5
        and line <= abs(place[out]) <= abs(end[out])
        and place[out] * end[out] > 0.0
    )


def _in_screen_opening(x: float, y: float) -> bool:
    opening = d.TILE_PLATE_SCREEN_OPENING_MM
    radius = d.TILE_PLATE_SCREEN_OPENING_RADIUS_MM
    inner = opening.grown(-radius)
    dx = max(inner.x0 - x, 0.0, x - inner.x1)
    dy = max(inner.y0 - y, 0.0, y - inner.y1)
    return hypot(dx, dy) < radius


def _towards_the_middle(screw: Point) -> Point:
    dx, dy = -screw[0], d.TILE_PLATE_CENTER_Y_MM - screw[1]
    return (dx / hypot(dx, dy), dy / hypot(dx, dy))


def _in_slot(place: Point, screw: Point, size: tuple[float, ...]) -> bool:
    """Inside a round-ended slot that points at the middle of the plate."""
    dx, dy = place[0] - screw[0], place[1] - screw[1]
    ax, ay = _towards_the_middle(screw)
    travel = (size[1] - size[0]) / 2.0
    along = min(max(dx * ax + dy * ay, -travel), travel)
    return hypot(dx - along * ax, dy - along * ay) < size[0] / 2.0


def _in_box(place: Point, centre: Point, side: float) -> bool:
    return max(abs(place[0] - centre[0]), abs(place[1] - centre[1])) < side / 2.0


def in_rect(place: Point, rect: Rect) -> bool:
    """Whether a place lies inside a rectangle."""
    return rect.x0 < place[0] < rect.x1 and rect.y0 < place[1] < rect.y1


@cache
def samples() -> tuple[tuple[Point, tuple[Span, ...]], ...]:
    """Places all over the plate, with extra ones on the small features of each square."""
    return tuple(
        (place, expected_section(*place))
        for place in (
            *_raster(),
            *_square_places(),
            *_screw_places(),
            *_screen_places(),
        )
        if not _near_an_edge(place)
    )


def _raster() -> Iterator[Point]:
    outline = d.TILE_PLATE_OUTLINE_MM.grown(-0.5)
    columns = int(outline.size_mm[0] // _STEP_MM) + 1
    rows = int(outline.size_mm[1] // _STEP_MM) + 1
    for column in range(columns):
        for row in range(rows):
            yield (outline.x0 + column * _STEP_MM, outline.y0 + row * _STEP_MM)


def _square_places() -> Iterator[Point]:
    """Corners and edges of every ring, window, pocket roof and groove."""
    ring = (
        d.TILE_PLATE_PIECE_SEAT_SIDE_MM + d.TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM
    ) / 4.0
    roof = (d.TILE_PLATE_LED_POCKET_MM[0] + d.TILE_PLATE_LED_WINDOW_MM[0]) / 4.0
    window = d.TILE_PLATE_LED_WINDOW_MM[0] / 2.0 - 0.1
    for square in d.BOARD_SQUARES:
        for centre, reaches in (
            (square.centre_mm, (0.0, ring, d.SQUARE_SIZE_MM / 2.0 - 0.2)),
            (square.led_position_mm, (0.0, roof, window)),
        ):
            for reach in reaches:
                for dx in (-reach, 0.0, reach):
                    for dy in (-reach, 0.0, reach):
                        yield (centre[0] + dx, centre[1] + dy)


def _screw_places() -> Iterator[Point]:
    """A close grid over every screw recess."""
    for x, y in d.TILE_PLATE_SCREW_POSITIONS_MM:
        for column in range(-12, 13):
            for row in range(-12, 13):
                yield (x + 0.37 * column, y + 0.37 * row)


def _screen_places() -> Iterator[Point]:
    """A close grid over both ends of the screen, where the plate covers it."""
    opening = d.TILE_PLATE_SCREEN_OPENING_MM
    for left in (opening.x0 - 7.5, opening.x1 - 2.5):
        for column in range(28):
            for row in range(163):
                yield (left + 0.37 * column, opening.y0 - 1.5 + 0.37 * row)


def _near_an_edge(place: Point) -> bool:
    here = expected_section(*place)
    return any(
        expected_section(place[0] + dx, place[1] + dy) != here
        for dx in (-_EDGE_MM, _EDGE_MM)
        for dy in (-_EDGE_MM, _EDGE_MM)
    )
