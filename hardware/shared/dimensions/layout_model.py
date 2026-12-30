"""Collision model: does every part fit, for each of the six Pi models?

Role: takes the bodies of `layout_bodies.py` and measures the distances that decide
whether the board can be built: part against part, parts against board openings, the
space above the floor and under the plate, and the walls between cuts in the case.
`violations(pi)` names every distance that is too small; `validate()` runs it for all
models on import. This is arithmetic on largest part sizes. It does not replace KiCad's
rule check, a mesh check or a trial assembly.
"""

from __future__ import annotations

from collections.abc import Iterator
from itertools import pairwise
from math import dist
from typing import NamedTuple

from shared.components.plate_screw import PLATE_SCREW_THREAD_DIAMETER_MM
from shared.components.rubber_foot import RUBBER_FOOT_DIAMETER_MM
from shared.components.threaded_insert import INSERT_MIN_WALL_MM
from shared.components.touchscreen import (
    TOUCHSCREEN_HOLE_DIAMETER_MM,
    TOUCHSCREEN_HOLES_MM,
    TOUCHSCREEN_PANEL,
    TOUCHSCREEN_PIN_PITCH_MM,
)

from .board import PCB_BOTTOM_EDGE_KEEPOUT_MM, PCB_PART_EDGE_CLEARANCE_MM
from .case import (
    CASE_FINGER_NOTCH_BOTTOM_Z_MM,
    CASE_INSERT_HOLE_DIAMETER_MM,
    CASE_PCB_LEDGE_OVERLAP_MM,
    CASE_ROCKER_POCKET_WIDTH_MM,
    PCB_MOUNTING_HOLE_DIAMETER_MM,
    PCB_SCREW_COPPER_KEEPOUT_RADIUS_MM,
)
from .layout_bodies import (
    CONTRACT,
    Body,
    BodyKind,
    Joint,
    Layout,
    fixed_bodies,
    pi_bodies,
    ribbon_plugs,
)
from .raspberry_pi import PI_SPACER_HOLE_DIAMETER_MM, PI_SPACER_POSITIONS_MM, PiModel
from .screen import (
    SCREEN_POST_BASE_DIAMETER_MM,
    SCREEN_POST_BASE_TOP_Z_MM,
    screen_on_board_rect,
    screen_on_board_xy,
)
from .shapes import Circle, Rect, Span, gap, margin_inside, outline
from .stack import (
    CASE_FLOOR_MM,
    PCB_TOP_Z_MM,
    PCB_UNDERSIDE_Z_MM,
    TILE_PLATE_UNDERSIDE_Z_MM,
)
from .strip import ANTENNA_KEEPOUTS_MM
from .tile_plate import TILE_PLATE_GAP_PER_SIDE_MM, TILE_PLATE_SCREW_RECESS_MM

# Smallest distance to anything else, seen from above; of a pair the larger one counts.
# Printed and hanging things need more than parts that a machine places.
_CLEARANCE_MM = {
    BodyKind.BOARD_PART: 0.5,
    # A Hall sensor and its own capacitor are placed as one cell. At the largest size of
    # both, 0.405 mm stays between them.
    BodyKind.SENSOR_CELL: 0.4,
    BodyKind.SCREW_HEAD: 0.5,
    BodyKind.CASE: 1.0,
    BodyKind.SCREEN: 1.0,
    BodyKind.CABLE: 1.0,
    BodyKind.PI: 0.9,
    BodyKind.CARD: 0.9,
    BodyKind.ROCKER: 0.5,
    BodyKind.ROCKER_LEAD: 0.5,
    BodyKind.PLUG: 0.5,
}
# Spacers and the socket between them are fixed by holes in the same board.
_SPACER_CLEARANCE_MM = 0.4
# Bodies this far apart in height pass each other.
_HEIGHT_CLEARANCE_MM = 0.3

_PART_TO_OPENING_MM = 1.0
_SCREW_HEAD_TO_OPENING_MM = 0.4
_THROUGH_OPENING_MM = 1.0
_MOUNTING_HOLE_TO_OPENING_MM = 2.0
_SPACER_HOLE_TO_OPENING_MM = 1.5
# Strips of board left between the openings and in front of them. The case ledge carries
# the one in front of the Pi opening over its whole length.
_BOARD_WEB_MM = 8.0
_BOARD_WEB_ON_LEDGE_MM = 4.0
# Width that one plane layer needs to carry `+5V` from the input switch to the Pi.
_FIVE_VOLT_WIDTH_MM = 20.0
_FIVE_VOLT_GAP_MM = 0.3
# Kept free beside the `+5V` path for signals: above the screen opening, and the two
# sensor bus tracks between the path and the antenna area.
_SIGNALS_ABOVE_SCREEN_MM = 5.0
_SIGNALS_BESIDE_ANTENNA_MM = 2.0
# The display and touch lines pass between the Pi opening and the next part above it:
# eleven tracks, 0.6 mm from centre to centre.
_SIGNALS_ABOVE_PI_MM = 6.0

_ON_THE_BOARD = (BodyKind.BOARD_PART, BodyKind.SENSOR_CELL, BodyKind.SCREW_HEAD)

# The play of the board in its pocket.
_BOARD_PART_TO_LEDGE_MM = PCB_BOTTOM_EDGE_KEEPOUT_MM - CASE_PCB_LEDGE_OVERLAP_MM
_HANGING_TO_LEDGE_MM = 1.0
_ABOVE_FLOOR_MM = 0.8
# All the play of an M3 screw in a hole of the screen module is left for its tolerance.
_SCREEN_SCREW_PLAY_MM = 0.1
_SCREEN_SCREW_TO_PANEL_MM = 0.5
# How far a plug of the ribbon that sits one pin off reaches over the foot of a post.
_PLUG_ONTO_POST_MM = 0.4
_UNDER_PLATE_MM = 0.15
_PI_UNDER_PLATE_MM = 1.0
_GLASS_TO_PLATE_MM = 0.55
# A body has to lie this far inside a hollow of the plate to use its extra height.
_INSIDE_RELIEF_MM = 0.5

_CASE_WALL_MM = 2.0
_PLUG_TO_WALL_MM = 1.0
_FRAME_ABOVE_USB_MM = 1.5
_RECESS_LAND_MM = 1.5
_FOOT_TO_EDGE_MM = 2.0
_FOOT_TO_HATCH_MM = 1.0
_FOOT_TO_HOLE_MM = 1.5
_CARD_CLEARANCE_MM = 1.0
_CARD_FREE_OF_PI_MM = 0.5


class Check(NamedTuple):
    """One measured distance and the smallest one allowed."""

    subject: str
    distance_mm: float
    required_mm: float

    @property
    def passes(self) -> bool:
        return self.distance_mm >= self.required_mm - 1e-6


def violations(pi: PiModel, layout: Layout = CONTRACT) -> tuple[str, ...]:
    """Every distance that is too small with this Pi, worst first."""
    failed = [check for check in checks(pi, layout) if not check.passes]
    failed.sort(key=lambda check: check.distance_mm - check.required_mm)
    return tuple(
        f"{subject}: {distance:.2f} mm, needs {required:g} mm"
        for subject, distance, required in failed
    )


def checks(pi: PiModel, layout: Layout = CONTRACT) -> Iterator[Check]:
    """Every distance the model measures, passed or not."""
    bodies = (*fixed_bodies(layout), *pi_bodies(pi))
    yield from _between_bodies(bodies)
    yield from _parts_on_the_board(layout, bodies)
    yield from _through_the_board(layout, bodies)
    yield from _holes_and_webs(layout)
    yield from _five_volt_path(layout, bodies)
    yield from _signals_above_the_pi(layout, bodies)
    yield from _under_the_board(layout, bodies)
    yield from _screen_screws(layout, bodies)
    yield from _wrong_plugs(layout)
    yield from _under_the_plate(layout, bodies)
    yield from _front_wall(layout, bodies)
    yield from _plate_screws(layout)
    yield from _finger_notches(layout)
    yield from _floor(layout)
    yield from _card_way(layout, bodies)


def _neighbours(bodies: tuple[Body, ...]) -> Iterator[tuple[Body, Body]]:
    """Pairs that lie close enough along X to matter; the rest cannot fail a check."""
    reach = max(_CLEARANCE_MM.values())
    waiting: list[Body] = []
    for body in sorted(bodies, key=lambda body: body.outline.x0):
        waiting = [
            earlier
            for earlier in waiting
            if earlier.outline.x1 + reach >= body.outline.x0
        ]
        yield from ((earlier, body) for earlier in waiting)
        waiting.append(body)


def _between_bodies(bodies: tuple[Body, ...]) -> Iterator[Check]:
    for a, b in _neighbours(bodies):
        height_gap = max(a.z_mm[0], b.z_mm[0]) - min(a.z_mm[1], b.z_mm[1])
        if height_gap >= _HEIGHT_CLEARANCE_MM - 1e-9 or a.joints & b.joints:
            continue
        required = (
            _SPACER_CLEARANCE_MM
            if BodyKind.SPACER in (a.kind, b.kind)
            else max(_CLEARANCE_MM[a.kind], _CLEARANCE_MM[b.kind])
        )
        yield Check(f"{a.name} to {b.name}", gap(a.shape, b.shape), required)


def _parts_on_the_board(layout: Layout, bodies: tuple[Body, ...]) -> Iterator[Check]:
    openings = (
        ("the screen opening", layout.screen_opening),
        ("the Pi opening", layout.pi_opening),
    )
    for body in bodies:
        # The USB-C socket stands past the board edge on purpose.
        if body.kind not in _ON_THE_BOARD or Joint.USB in body.joints:
            continue
        yield Check(
            f"{body.name} to the board edge",
            margin_inside(body.shape, layout.board),
            PCB_PART_EDGE_CLEARANCE_MM,
        )
        head = body.kind is BodyKind.SCREW_HEAD
        for name, opening in openings:
            yield Check(
                f"{body.name} to {name}",
                gap(body.shape, opening),
                _SCREW_HEAD_TO_OPENING_MM if head else _PART_TO_OPENING_MM,
            )
        if not head:
            for area in ANTENNA_KEEPOUTS_MM:
                yield Check(
                    f"{body.name} to the antenna area {area.centre_mm}",
                    gap(body.shape, area),
                    0.0,
                )


def _through_the_board(layout: Layout, bodies: tuple[Body, ...]) -> Iterator[Check]:
    reaching = (BodyKind.SCREEN, BodyKind.PI, BodyKind.CABLE, BodyKind.CASE)
    for body in bodies:
        low, high = body.z_mm
        if body.kind in reaching and low < PCB_TOP_Z_MM and high > PCB_UNDERSIDE_Z_MM:
            yield Check(
                f"{body.name} inside its board opening",
                max(
                    margin_inside(body.shape, layout.screen_opening),
                    margin_inside(body.shape, layout.pi_opening),
                ),
                _THROUGH_OPENING_MM,
            )


def _holes_and_webs(layout: Layout) -> Iterator[Check]:
    screen, pi, board = layout.screen_opening, layout.pi_opening, layout.board
    for name, x, y, diameter, required in (
        *(
            (
                "screw hole",
                x,
                y,
                PCB_MOUNTING_HOLE_DIAMETER_MM,
                _MOUNTING_HOLE_TO_OPENING_MM,
            )
            for x, y in layout.board_screws
        ),
        *(
            (
                "spacer hole",
                x,
                y,
                PI_SPACER_HOLE_DIAMETER_MM,
                _SPACER_HOLE_TO_OPENING_MM,
            )
            for x, y in PI_SPACER_POSITIONS_MM
        ),
    ):
        hole = Circle(x, y, diameter / 2.0)
        distance = min(gap(hole, screen), gap(hole, pi))
        yield Check(f"{name} ({x:g}, {y:g}) to an opening", distance, required)
    yield Check("board between the openings", pi.x0 - screen.x1, _BOARD_WEB_MM)
    yield Check("board in front of the screen", screen.y0 - board.y0, _BOARD_WEB_MM)
    yield Check("board in front of the Pi", pi.y0 - board.y0, _BOARD_WEB_ON_LEDGE_MM)


def _five_volt_path(layout: Layout, bodies: tuple[Body, ...]) -> Iterator[Check]:
    """The `+5V` plane runs above the screen, past one boss, then down to the Pi."""
    sensors = min(
        body.outline.y0 for body in bodies if body.kind is BodyKind.SENSOR_CELL
    )
    top = sensors - _FIVE_VOLT_GAP_MM
    opening_top = layout.screen_opening.y1 + _PART_TO_OPENING_MM
    yield Check(
        "+5V path above the screen opening",
        top - opening_top - _SIGNALS_ABOVE_SCREEN_MM,
        _FIVE_VOLT_WIDTH_MM,
    )
    keepout = PCB_SCREW_COPPER_KEEPOUT_RADIUS_MM + _FIVE_VOLT_GAP_MM
    antenna = min(area.x0 for area in ANTENNA_KEEPOUTS_MM if area.x1 >= layout.board.x1)
    for x, y in layout.board_screws:
        if not (y < sensors and layout.pi_opening.x1 < x < antenna):
            continue
        yield Check(
            f"+5V path past the screw ({x:g}, {y:g})",
            top - (y + keepout),
            _FIVE_VOLT_WIDTH_MM,
        )
        yield Check(
            f"+5V path beside the screw ({x:g}, {y:g})",
            antenna - _SIGNALS_BESIDE_ANTENNA_MM - (x + keepout),
            _FIVE_VOLT_WIDTH_MM,
        )


def _signals_above_the_pi(layout: Layout, bodies: tuple[Body, ...]) -> Iterator[Check]:
    """The way of the display and touch lines from the Pi header to their connector."""
    opening = layout.pi_opening
    for body in bodies:
        outline = body.outline
        above = outline.x0 < opening.x1 and outline.x1 > opening.x0
        if body.kind in _ON_THE_BOARD and above and outline.y0 >= opening.y1:
            yield Check(
                f"signals between the Pi opening and {body.name}",
                outline.y0 - opening.y1 - _PART_TO_OPENING_MM,
                _SIGNALS_ABOVE_PI_MM,
            )


def _under_the_board(layout: Layout, bodies: tuple[Body, ...]) -> Iterator[Check]:
    hanging = (
        BodyKind.PI,
        BodyKind.CABLE,
        BodyKind.SPACER,
        BodyKind.SCREEN,
        BodyKind.ROCKER_LEAD,
    )
    for body in bodies:
        if body.z_mm[0] >= PCB_UNDERSIDE_Z_MM or Joint.USB in body.joints:
            continue
        if body.kind is BodyKind.BOARD_PART:
            to_ledge = _BOARD_PART_TO_LEDGE_MM
        elif body.kind in hanging:
            to_ledge = _HANGING_TO_LEDGE_MM
        else:
            continue
        yield Check(
            f"{body.name} to the case ledge",
            margin_inside(body.shape, layout.cavity),
            to_ledge,
        )
        yield Check(
            f"{body.name} above the floor",
            body.z_mm[0] - CASE_FLOOR_MM,
            _ABOVE_FLOOR_MM,
        )


def _screen_screws(layout: Layout, bodies: tuple[Body, ...]) -> Iterator[Check]:
    """Each screw goes through its hole in the bought module into the post below."""
    play = (TOUCHSCREEN_HOLE_DIAMETER_MM - PLATE_SCREW_THREAD_DIAMETER_MM) / 2.0
    for hole, post in zip(TOUCHSCREEN_HOLES_MM, layout.screen_posts, strict=True):
        x, y = screen_on_board_xy(hole)
        yield Check(
            f"screen hole ({x:g}, {y:g}) to the screw in its post",
            play - dist((x, y), post),
            _SCREEN_SCREW_PLAY_MM,
        )
    panel = screen_on_board_rect(TOUCHSCREEN_PANEL)
    for body in bodies:
        if body.name.startswith("screen screw "):
            yield Check(
                f"{body.name} to the panel",
                gap(body.shape, panel),
                _SCREEN_SCREW_TO_PANEL_MM,
            )


def _wrong_plugs(layout: Layout) -> Iterator[Check]:
    """A plug of the ribbon that sits one pin off meets the foot of a post.

    The plugs have no key. One pin off, 5 V reach the ground of the screen, so the case must
    not close over it.
    """
    radius = SCREEN_POST_BASE_DIAMETER_MM / 2.0
    posts = [Circle(x, y, radius) for x, y in layout.screen_posts]
    for plug in ribbon_plugs(layout):
        right = plug.outline
        for side, offset in (
            ("rear", TOUCHSCREEN_PIN_PITCH_MM),
            ("front", -TOUCHSCREEN_PIN_PITCH_MM),
        ):
            wrong = Rect(right.x0, right.x1, right.y0 + offset, right.y1 + offset)
            over_the_foot = max(-gap(wrong, post) for post in posts)
            below_its_top = SCREEN_POST_BASE_TOP_Z_MM - plug.z_mm[0]
            yield Check(
                f"{plug.name}, one pin too far to the {side}, onto a post",
                min(over_the_foot, below_its_top),
                _PLUG_ONTO_POST_MM,
            )


def _under_the_plate(layout: Layout, bodies: tuple[Body, ...]) -> Iterator[Check]:
    for body in bodies:
        top = body.z_mm[1]
        if body.kind in (BodyKind.CASE, BodyKind.PLUG) or top < PCB_TOP_Z_MM:
            continue
        if (
            body.kind is BodyKind.SCREEN
            and margin_inside(body.shape, layout.plate_screen_opening) > 0.0
        ):
            if top > TILE_PLATE_UNDERSIDE_Z_MM:
                yield Check(
                    f"{body.name} inside the plate opening",
                    margin_inside(body.shape, layout.plate_screen_opening),
                    _GLASS_TO_PLATE_MM,
                )
            continue
        hollows = (
            (layout.plate_relief, layout.plate_relief_depth_mm),
            *((outline(shape), depth) for shape, depth in layout.plate_pockets),
        )
        extra_height = max(
            (
                depth
                for hollow, depth in hollows
                if margin_inside(body.shape, hollow) >= _INSIDE_RELIEF_MM
            ),
            default=0.0,
        )
        yield Check(
            f"{body.name} under the plate",
            TILE_PLATE_UNDERSIDE_Z_MM + extra_height - top,
            _PI_UNDER_PLATE_MM if body.kind is BodyKind.PI else _UNDER_PLATE_MM,
        )


def _front_wall(layout: Layout, bodies: tuple[Body, ...]) -> Iterator[Check]:
    x_mm, z_mm = layout.usb_opening_x_mm, layout.usb_opening_z_mm
    plug = next(body for body in bodies if body.kind is BodyKind.PLUG)
    width = _play((plug.outline.x0, plug.outline.x1), x_mm)
    yield Check("USB-C plug beside its opening", width, _PLUG_TO_WALL_MM)
    height = _play(plug.z_mm, z_mm)
    yield Check("USB-C plug above and below its opening", height, _PLUG_TO_WALL_MM)
    yield Check(
        "case above the USB-C opening",
        TILE_PLATE_UNDERSIDE_Z_MM - z_mm[1],
        _FRAME_ABOVE_USB_MM,
    )
    pocket = _rocker_pocket_x(layout)
    yield Check(
        "ledge above the rocker pocket",
        PCB_UNDERSIDE_Z_MM - layout.rocker_pocket_z_mm[1],
        _CASE_WALL_MM,
    )
    # Cuts from left to right, between the two side walls of the cavity.
    cuts = sorted(
        (
            ("the side wall", (layout.case.x0, layout.cavity.x0)),
            ("the side wall", (layout.cavity.x1, layout.case.x1)),
            ("the rocker pocket", pocket),
            ("the USB-C opening", x_mm),
            *(("an air outlet", slot) for slot in layout.outlet_slots_x_mm),
        ),
        key=lambda cut: cut[1],
    )
    for (left_name, left), (right_name, right) in pairwise(cuts):
        side_wall = "the side wall" in (left_name, right_name)
        yield Check(
            f"front wall from {left_name} to {right_name}",
            right[0] - left[1],
            0.0 if side_wall else _CASE_WALL_MM,
        )
    yield Check(
        "ledge above the air outlets",
        PCB_UNDERSIDE_Z_MM - layout.outlet_slot_z_mm[1],
        _CASE_WALL_MM,
    )


def _plate_screws(layout: Layout) -> Iterator[Check]:
    wall_cuts = {
        "the rocker pocket": _rocker_pocket_x(layout),
        "the USB-C opening": layout.usb_opening_x_mm,
        **{
            f"the air outlet at x {slot[0]:g}": slot
            for slot in layout.outlet_slots_x_mm
        },
    }
    for x, y in layout.plate_screws:
        name = f"plate screw ({x:g}, {y:g})"
        insert = Circle(x, y, CASE_INSERT_HOLE_DIAMETER_MM / 2.0)
        # The recess is longer than wide and turned; its longest half counts all round.
        recess = Circle(x, y, max(TILE_PLATE_SCREW_RECESS_MM[:2]) / 2.0)
        yield Check(
            f"{name}: insert to the board pocket",
            gap(insert, layout.board_pocket),
            INSERT_MIN_WALL_MM,
        )
        yield Check(
            f"{name}: recess to the plate edge",
            margin_inside(recess, layout.plate),
            _RECESS_LAND_MM,
        )
        yield Check(
            f"{name}: recess to the screen opening",
            gap(recess, layout.plate_screen_opening),
            _CASE_WALL_MM,
        )
        for cut_name, (x0, x1) in wall_cuts.items():
            cut = Rect(x0, x1, layout.case.y0, layout.cavity.y0)
            yield Check(
                f"{name}: insert to {cut_name}", gap(insert, cut), _CASE_WALL_MM
            )
    rim = margin_inside(layout.plate, layout.case) - TILE_PLATE_GAP_PER_SIDE_MM
    yield Check("rim beside the plate", rim, _CASE_WALL_MM)


def _finger_notches(layout: Layout) -> Iterator[Check]:
    openings = (
        (layout.usb_opening_x_mm, layout.usb_opening_z_mm[1]),
        *((slot, layout.outlet_slot_z_mm[1]) for slot in layout.outlet_slots_x_mm),
    )
    for notch in layout.finger_notches:
        name = f"finger notch at x {notch.centre_mm[0]:g}"
        yield Check(f"{name} to the board pocket", gap(notch, layout.board_pocket), 2.0)
        yield Check(f"{name} under the plate", notch.y1 - layout.plate.y0, 1.0)
        for x, y in layout.plate_screws:
            insert = Circle(x, y, CASE_INSERT_HOLE_DIAMETER_MM / 2.0)
            yield Check(
                f"{name} to the plate screw ({x:g}, {y:g})",
                gap(notch, insert),
                INSERT_MIN_WALL_MM,
            )
        for (x0, x1), top in openings:
            beside = max(x0 - notch.x1, notch.x0 - x1)
            above = CASE_FINGER_NOTCH_BOTTOM_Z_MM - top
            yield Check(
                f"{name} to the opening at x {x0:g}", max(beside, above), _CASE_WALL_MM
            )


def _floor(layout: Layout) -> Iterator[Check]:
    for x, y in layout.feet:
        name = f"foot ({x:g}, {y:g})"
        foot = Circle(x, y, RUBBER_FOOT_DIAMETER_MM / 2.0)
        edge = margin_inside(foot, layout.case)
        yield Check(f"{name} to the case edge", edge, _FOOT_TO_EDGE_MM)
        hatch = gap(foot, layout.hatch_cover)
        yield Check(f"{name} to the hatch cover", hatch, _FOOT_TO_HATCH_MM)
        for vent in layout.vents:
            distance = gap(foot, vent)
            yield Check(
                f"{name} to the vent at {vent.y0:g}", distance, _FOOT_TO_HOLE_MM
            )
    for vent in layout.vents:
        yield Check(
            f"vent at {vent.y0:g} to the hatch cover",
            gap(vent, layout.hatch_cover),
            _CASE_WALL_MM,
        )
        for x, y in layout.board_screws:
            boss = Circle(x, y, CASE_INSERT_HOLE_DIAMETER_MM / 2.0 + INSERT_MIN_WALL_MM)
            yield Check(
                f"vent at {vent.y0:g} to the boss ({x:g}, {y:g})", gap(vent, boss), 0.0
            )


def _card_way(layout: Layout, bodies: tuple[Body, ...]) -> Iterator[Check]:
    """The card leaves towards +X into its pocket in the wall, then down the hatch."""
    opening, cover = layout.hatch_opening, layout.hatch_cover
    for x, y in layout.hatch_screws:
        name = f"hatch screw ({x:g}, {y:g})"
        insert = Circle(x, y, CASE_INSERT_HOLE_DIAMETER_MM / 2.0)
        yield Check(f"{name} to the hatch", gap(insert, opening), INSERT_MIN_WALL_MM)
        outside = margin_inside(insert, layout.case)
        yield Check(f"{name} to the outside", outside, _CASE_WALL_MM)
        yield Check(
            f"{name} to the cavity", gap(insert, layout.cavity), INSERT_MIN_WALL_MM
        )
        yield Check(f"{name} inside the cover", margin_inside(insert, cover), 1.0)
    yield Check("hatch cover over its opening", margin_inside(opening, cover), 1.0)
    yield Check("hatch cover to the outside", margin_inside(cover, layout.case), 1.0)
    skin = layout.case.x1 - opening.x1
    yield Check("side wall beside the card pocket", skin, _CASE_WALL_MM)
    cut = layout.card_ledge_cut
    yield Check(
        "ledge cut meets the cavity and the board pocket",
        -max(cut.x0 - layout.cavity.x1, layout.board_pocket.x1 - cut.x1),
        0.0,
    )
    card = next(body for body in bodies if body.kind is BodyKind.CARD)
    outline = card.outline
    beside = (outline.y0, outline.y1)
    pi_edge = max(body.outline.x1 for body in bodies if body.kind is BodyKind.PI)
    held_by_pi = pi_edge - outline.x0
    way_out = opening.x1 - outline.x1
    yield Check(
        "card clear of the Pi in its pocket", way_out - held_by_pi, _CARD_FREE_OF_PI_MM
    )
    height = _play(card.z_mm, layout.card_pocket_z_mm)
    for subject, distance in (
        ("card above and below in its pocket", height),
        ("card beside its pocket", _play(beside, (opening.y0, opening.y1))),
        ("card tip to the end of the ledge cut", cut.x1 - outline.x1),
        ("card beside the ledge cut", _play(beside, (cut.y0, cut.y1))),
    ):
        yield Check(subject, distance, _CARD_CLEARANCE_MM)


def _rocker_pocket_x(layout: Layout) -> Span:
    half = CASE_ROCKER_POCKET_WIDTH_MM / 2.0
    return (layout.rocker_x_mm - half, layout.rocker_x_mm + half)


def _play(inner: Span, outer: Span) -> float:
    """The smaller space left at the two ends of a range inside another."""
    return min(inner[0] - outer[0], outer[1] - inner[1])
