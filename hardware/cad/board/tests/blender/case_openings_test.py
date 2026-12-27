"""The openings of the case: front wall, card hatch, vents, finger notches, foot marks."""

from __future__ import annotations

import sys
import unittest
from collections.abc import Iterator
from typing import TYPE_CHECKING, ClassVar

from cad.board.tests.blender.sections import (
    EDGE_MM,
    Axis,
    Section,
    inner_points,
    lines,
    outer_points,
)
from cad.components.printable.board_case import (
    FOOT_MARK_DEPTH_MM,
    FOOT_MARK_DIAMETER_MM,
    BoardCase,
)
from shared import dimensions as shared
from shared.dimensions import Circle, Rect
from shared.dimensions.shapes import Span

if TYPE_CHECKING:
    from cad.board.tests.blender.part_probe import PartProbe

FLOOR = (0.0, shared.CASE_FLOOR_MM)
LEDGE = (0.0, shared.PCB_UNDERSIDE_Z_MM)
SHELF = (0.0, shared.TILE_PLATE_UNDERSIDE_Z_MM)
RIM = (0.0, shared.CASE_HEIGHT_MM)
FRONT_MM = shared.CASE_OUTLINE_MM.y0
# The front wall below the board, from its outer face to the cavity.
FRONT_WALL = (FRONT_MM, shared.CASE_CAVITY_OUTLINE_MM.y0)
PANEL = (FRONT_MM, FRONT_MM + shared.CASE_ROCKER_PANEL_THICKNESS_MM)

# Openings of the front wall as rectangles in X and Z.
ROCKER_APERTURE = Rect.centred(
    (shared.CASE_ROCKER_APERTURE_CENTER_X_MM, shared.CASE_ROCKER_APERTURE_CENTER_Z_MM),
    shared.CASE_ROCKER_APERTURE_MM,
)
ROCKER_POCKET = Rect(
    shared.CASE_ROCKER_APERTURE_CENTER_X_MM - shared.CASE_ROCKER_POCKET_WIDTH_MM / 2.0,
    shared.CASE_ROCKER_APERTURE_CENTER_X_MM + shared.CASE_ROCKER_POCKET_WIDTH_MM / 2.0,
    *shared.CASE_ROCKER_POCKET_Z_MM,
)
USB_OPENING = Rect(*shared.CASE_USB_OPENING_X_MM, *shared.CASE_USB_OPENING_Z_MM)
OUTLETS = {
    f"outlet at x {slot[0]:g}": Rect(*slot, *shared.CASE_OUTLET_SLOT_Z_MM)
    for slot in shared.CASE_OUTLET_SLOTS_X_MM
}


def rocker_sections() -> Iterator[Section]:
    """The rocker snaps into a thin panel with room for its latches behind it."""
    yield from lines(
        "rocker aperture", Axis.Y, inner_points(ROCKER_APERTURE), (), FRONT_WALL
    )
    yield from lines(
        "rocker panel", Axis.Y, outer_points(ROCKER_APERTURE), (PANEL,), FRONT_WALL
    )
    # All inner points but the middle, which lies in the aperture.
    yield from lines(
        "rocker panel", Axis.Y, inner_points(ROCKER_POCKET)[1:], (PANEL,), FRONT_WALL
    )
    left, right, _below, above = outer_points(ROCKER_POCKET)
    yield from lines(
        "rocker pocket", Axis.Y, (left, right, above), (FRONT_WALL,), FRONT_WALL
    )


def front_opening_sections() -> Iterator[Section]:
    """USB-C and air pass straight through the wall under a closed frame."""
    for name, opening in {"USB-C opening": USB_OPENING, **OUTLETS}.items():
        yield from lines(name, Axis.Y, inner_points(opening), (), FRONT_WALL)
        for x, z in outer_points(opening):
            yield Section(name, Axis.Y, (x, z), (_front_wall_at(z),), FRONT_WALL)
    # Seen from above, the frame over the USB-C plug closes the ring under the plate.
    frame_y = (FRONT_MM + shared.PCB_POCKET_OUTLINE_MM.y0) / 2.0
    yield Section(
        "USB-C opening",
        Axis.Z,
        (USB_OPENING.centre_mm[0], frame_y),
        ((0.0, USB_OPENING.y0), (USB_OPENING.y1, SHELF[1])),
    )


def _front_wall_at(z: float) -> Span:
    """The wall with the board ledge, or above the ledge the wall alone."""
    if z < LEDGE[1]:
        return FRONT_WALL
    return (FRONT_MM, shared.PCB_POCKET_OUTLINE_MM.y0)


def hatch_sections() -> Iterator[Section]:
    """The card gets out: through the wall pocket, past the ledge, down the floor."""
    hatch, cut = shared.CASE_HATCH_OPENING_MM, shared.CASE_CARD_LEDGE_CUT_MM
    roof = shared.CASE_CARD_POCKET_Z_MM[1]
    cavity_edge = shared.CASE_CAVITY_OUTLINE_MM.x1
    left, right, front, rear = outer_points(hatch)
    yield from lines("hatch", Axis.Z, inner_points(hatch), (), FLOOR)
    yield from lines("hatch", Axis.Z, (left, front, rear), (FLOOR,), FLOOR)
    # Between the pocket and the outside: the thin skin of the side wall.
    skin = (hatch.x1, shared.CASE_OUTLINE_MM.x1)
    middle_y = hatch.centre_mm[1]
    for y in (hatch.y0 + EDGE_MM, middle_y, hatch.y1 - EDGE_MM):
        for z in (EDGE_MM, FLOOR[1], roof - EDGE_MM):
            yield Section(
                "card pocket skin", Axis.X, (y, z), (skin,), (cut.x1, skin[1])
            )
    # Outboard of the ledge cut the pocket has a roof; beside it the wall is whole.
    yield Section(
        "card pocket", Axis.Z, (right[0] - 1.0, middle_y), ((roof, SHELF[1]),)
    )
    for y in (front[1], rear[1]):
        x = (cut.x1 + hatch.x1) / 2.0
        yield Section("card pocket", Axis.Z, (x, y), (SHELF,))
    ledge = Rect(cavity_edge + EDGE_MM, cut.x1, cut.y0, cut.y1)
    above_pocket = (roof, LEDGE[1])
    yield from lines("ledge cut", Axis.Z, inner_points(ledge), (), above_pocket)
    _, _, before, behind = outer_points(ledge)
    yield from lines(
        "ledge cut", Axis.Z, (before, behind), (above_pocket,), above_pocket
    )


def vent_sections() -> Iterator[Section]:
    """Six slots go through the floor under the Pi."""
    for vent in shared.CASE_VENTS_MM:
        name = f"vent at {vent.y0:g}"
        yield from lines(name, Axis.Z, inner_points(vent), ())
        yield from lines(name, Axis.Z, outer_points(vent), (FLOOR,))


def notch_sections() -> Iterator[Section]:
    """Two notches in the front rim reach under the edge of the plate."""
    bottom = shared.CASE_FINGER_NOTCH_BOTTOM_Z_MM
    above = (bottom - 1.0, RIM[1])
    under_plate = shared.TILE_PLATE_OUTLINE_MM.y0 + EDGE_MM
    for notch in shared.CASE_FINGER_NOTCHES_MM:
        name = f"finger notch at x {notch.centre_mm[0]:g}"
        points = (*inner_points(notch), (notch.centre_mm[0], under_plate))
        yield from lines(name, Axis.Z, points, ((0.0, bottom),), above)
        left, right, _front, rear = outer_points(notch)
        # Beside the notch the line falls between plate and rim, or through the rim.
        yield Section(name, Axis.Z, rear, (SHELF,), above)
        for x in (left[0], right[0]):
            yield Section(name, Axis.Z, (x, FRONT_MM + 1.0), (RIM,), above)


def foot_sections() -> Iterator[Section]:
    """A shallow round recess shows where each rubber foot goes."""
    low = (-1.0, FLOOR[1] - 1.0)
    for x, y in shared.CASE_FOOT_POSITIONS_MM:
        name = f"foot ({x:g}, {y:g})"
        mark = Circle(x, y, FOOT_MARK_DIAMETER_MM / 2.0)
        inside: Span = (FOOT_MARK_DEPTH_MM, low[1])
        yield from lines(name, Axis.Z, inner_points(mark), (inside,), low)
        yield from lines(name, Axis.Z, outer_points(mark), (FLOOR,), low)


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class CaseOpeningsTest(unittest.TestCase):
    case: ClassVar[PartProbe]

    @classmethod
    def setUpClass(cls) -> None:
        from cad.board.tests.blender.part_probe import PartProbe, printed_part

        cls.case = PartProbe(printed_part(BoardCase()))

    def test_the_rocker_gets_a_thin_panel_with_a_free_back(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(rocker_sections())
        self.assertEqual(self.case.faults(sections), {})
        x, z = ROCKER_POCKET.x0, ROCKER_APERTURE.centre_mm[1]
        thick_panel = Prism(
            Rect(x, x + 2.0, PANEL[1] - 0.5, PANEL[1] + 0.5), (z - 2.0, z + 2.0)
        )
        with self.case.with_lump(thick_panel) as broken:
            self.assertEqual(set(broken.faults(sections)), {"rocker panel"})
        left = ROCKER_APERTURE.x0
        burr = Prism(Rect(left - 1.0, left + 0.2, *PANEL), (z - 1.0, z + 1.0))
        with self.case.with_lump(burr) as broken:
            self.assertEqual(set(broken.faults(sections)), {"rocker aperture"})
        thin_panel = Prism(
            Rect(left - 1.0, left + 1.0, PANEL[1] - 0.3, PANEL[1] + 0.5),
            (z - 1.0, z + 1.0),
        )
        with self.case.with_hole(thin_panel) as broken:
            self.assertEqual(set(broken.faults(sections)), {"rocker panel"})

    def test_plug_and_air_pass_through_the_front_wall(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(front_opening_sections())
        self.assertEqual(self.case.faults(sections), {})
        for name, opening in {"USB-C opening": USB_OPENING, **OUTLETS}.items():
            x, z = opening.centre_mm
            skin = Prism(
                Rect.centred((x, FRONT_WALL[1] - 1.0), (2.0, 0.4)),
                (opening.y0 - 1.0, z + 1.0),
            )
            with (
                self.subTest(opening=name),
                self.case.with_lump(skin) as broken,
            ):
                self.assertEqual(set(broken.faults(sections)), {name})

    def test_the_card_leaves_through_pocket_ledge_and_hatch(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(hatch_sections())
        self.assertEqual(self.case.faults(sections), {})
        hatch, cut = shared.CASE_HATCH_OPENING_MM, shared.CASE_CARD_LEDGE_CUT_MM
        y = hatch.centre_mm[1]
        roof = shared.CASE_CARD_POCKET_Z_MM[1]
        ledge_x = (shared.CASE_CAVITY_OUTLINE_MM.x1 + cut.x1) / 2.0
        ledge = Prism(Rect(ledge_x - 0.5, cut.x1 + 0.5, y - 1.0, y + 1.0), (15.0, 16.0))
        skin = Prism(Rect(hatch.x0 - 1.0, hatch.x0 + 0.2, y - 1.0, y + 1.0), FLOOR)
        for name, lump in (("ledge cut", ledge), ("hatch", skin)):
            with self.subTest(blocked=name), self.case.with_lump(lump) as broken:
                self.assertEqual(set(broken.faults(sections)), {name})
        thin_skin = Prism(
            Rect(hatch.x1 - 0.5, hatch.x1 + 1.0, y - 1.0, y + 1.0), (-0.5, roof - 1.0)
        )
        with self.case.with_hole(thin_skin) as broken:
            self.assertEqual(set(broken.faults(sections)), {"card pocket skin"})

    def test_every_vent_is_open_at_its_place(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(vent_sections())
        self.assertEqual(self.case.faults(sections), {})
        for vent in shared.CASE_VENTS_MM:
            name = f"vent at {vent.y0:g}"
            film = Prism(vent.grown(0.5), (1.0, 1.2))
            with self.subTest(vent=name), self.case.with_lump(film) as broken:
                self.assertEqual(set(broken.faults(sections)), {name})

    def test_finger_notches_reach_under_the_plate(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(notch_sections())
        self.assertEqual(self.case.faults(sections), {})
        notch = shared.CASE_FINGER_NOTCHES_MM[0]
        name = f"finger notch at x {notch.centre_mm[0]:g}"
        short = Prism(
            Rect(notch.x0 - 1.0, notch.x1 + 1.0, notch.y1 - 1.0, notch.y1 + 1.0),
            (shared.CASE_FINGER_NOTCH_BOTTOM_Z_MM - 1.0, SHELF[1]),
        )
        with self.case.with_lump(short) as broken:
            self.assertEqual(set(broken.faults(sections)), {name})

    def test_every_foot_has_its_mark_on_the_underside(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(foot_sections())
        self.assertEqual(self.case.faults(sections), {})
        x, y = shared.CASE_FOOT_POSITIONS_MM[-1]
        filled = Prism(Circle(x, y, FOOT_MARK_DIAMETER_MM / 2.0 + 1.0), (0.0, 1.0))
        with self.case.with_lump(filled) as broken:
            self.assertEqual(set(broken.faults(sections)), {f"foot ({x:g}, {y:g})"})
