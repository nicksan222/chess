"""The tub of the case: one closed solid with the right outside, walls, ledge and floor."""

from __future__ import annotations

import sys
import unittest
from collections.abc import Iterator
from itertools import product
from math import sqrt
from typing import TYPE_CHECKING, ClassVar, cast
from unittest.mock import patch

from cad.board.tests.blender.sections import EDGE_MM, Axis, Section, lines
from cad.components.printable.board_case import FOOT_MARK_DIAMETER_MM, BoardCase
from shared import dimensions as shared
from shared.dimensions import Circle, Rect
from shared.dimensions.shapes import Point, Span, gap

if TYPE_CHECKING:
    from cad.board.tests.blender.part_probe import PartProbe

OUTSIDE = shared.CASE_OUTLINE_MM
FLOOR = (0.0, shared.CASE_FLOOR_MM)
LEDGE = (0.0, shared.PCB_UNDERSIDE_Z_MM)
SHELF = (0.0, shared.TILE_PLATE_UNDERSIDE_Z_MM)
RIM = (0.0, shared.CASE_HEIGHT_MM)
# A line across the case here meets walls only: no boss, post, foot or opening.
PLAIN_X_MM = 100.0
PLAIN_Y_MM = 100.0
FLOOR_GRID_MM = 10.0
FEATURE_LISTS = (
    "CASE_FOOT_POSITIONS_MM",
    "CASE_HATCH_SCREW_POSITIONS_MM",
    "CASE_OUTLET_SLOTS_X_MM",
    "CASE_VENTS_MM",
    "PCB_SUPPORT_POSITIONS_MM",
    "SCREEN_POST_POSITIONS_MM",
)


def wall_sections() -> Iterator[Section]:
    """The three steps of the tub, each cut level at its middle height."""
    for name, space, (bottom, top) in (
        ("cavity", shared.CASE_CAVITY_OUTLINE_MM, (FLOOR[1], LEDGE[1])),
        ("board pocket", shared.PCB_POCKET_OUTLINE_MM, (LEDGE[1], SHELF[1])),
        ("plate rebate", shared.CASE_PLATE_REBATE_OUTLINE_MM, (SHELF[1], RIM[1])),
    ):
        z = (bottom + top) / 2.0
        yield Section(
            name,
            Axis.X,
            (PLAIN_Y_MM, z),
            ((OUTSIDE.x0, space.x0), (space.x1, OUTSIDE.x1)),
        )
        yield Section(
            name,
            Axis.Y,
            (PLAIN_X_MM, z),
            ((OUTSIDE.y0, space.y0), (space.y1, OUTSIDE.y1)),
        )


def step_sections() -> Iterator[Section]:
    """The height of floor, ledge, shelf and rim on all four sides."""
    cavity = shared.CASE_CAVITY_OUTLINE_MM
    pocket = shared.PCB_POCKET_OUTLINE_MM
    rebate = shared.CASE_PLATE_REBATE_OUTLINE_MM
    for name, solid, inner, outer in (
        ("ledge", LEDGE, cavity, pocket),
        ("shelf", SHELF, pocket, rebate),
        ("rim", RIM, rebate, OUTSIDE),
    ):
        for x in _middles((outer.x0, inner.x0), (inner.x1, outer.x1)):
            yield Section(name, Axis.Z, (x, PLAIN_Y_MM), (solid,))
        for y in _middles((outer.y0, inner.y0), (inner.y1, outer.y1)):
            yield Section(name, Axis.Z, (PLAIN_X_MM, y), (solid,))


def _middles(*spans: Span) -> tuple[float, ...]:
    return tuple(sum(span) / 2.0 for span in spans)


def corner_sections() -> Iterator[Section]:
    """Round upright corners outside, square ones where the square board drops in."""
    radius = shared.CASE_OUTER_RADIUS_MM
    centres = OUTSIDE.grown(-radius)
    pocket = shared.PCB_POCKET_OUTLINE_MM.grown(-EDGE_MM)
    diagonal = sqrt(0.5)
    for right, rear in product((False, True), repeat=2):
        x, y = _corner(centres, right=right, rear=rear)
        for reach, solid in ((radius - EDGE_MM, (RIM,)), (radius + EDGE_MM, ())):
            point = (
                x + (reach if right else -reach) * diagonal,
                y + (reach if rear else -reach) * diagonal,
            )
            yield Section("outer corner", Axis.Z, point, solid)
        yield Section(
            "board corner",
            Axis.Z,
            _corner(pocket, right=right, rear=rear),
            (LEDGE,),
            (FLOOR[1], RIM[1]),
        )


def _corner(rect: Rect, *, right: bool, rear: bool) -> Point:
    return (rect.x1 if right else rect.x0, rect.y1 if rear else rect.y0)


def end_sections() -> Iterator[Section]:
    """The walls keep their full thickness down to the table and up to the rim."""
    rebate = shared.CASE_PLATE_REBATE_OUTLINE_MM
    yield Section(
        "bottom edge", Axis.X, (PLAIN_Y_MM, EDGE_MM), ((OUTSIDE.x0, OUTSIDE.x1),)
    )
    yield Section(
        "top edge",
        Axis.X,
        (PLAIN_Y_MM, RIM[1] - EDGE_MM),
        ((OUTSIDE.x0, rebate.x0), (rebate.x1, OUTSIDE.x1)),
    )


def floor_sections() -> Iterator[Section]:
    """A grid over the whole floor, wherever nothing stands on it or goes through it."""
    features = (
        *shared.CASE_VENTS_MM,
        shared.CASE_HATCH_OPENING_MM,
        *(
            Circle(x, y, shared.PCB_SUPPORT_BOSS_DIAMETER_MM / 2.0)
            for x, y in shared.PCB_SUPPORT_POSITIONS_MM
        ),
        *(
            Circle(x, y, shared.SCREEN_POST_BASE_DIAMETER_MM / 2.0)
            for x, y in shared.SCREEN_POST_POSITIONS_MM
        ),
        *(
            Circle(x, y, FOOT_MARK_DIAMETER_MM / 2.0)
            for x, y in shared.CASE_FOOT_POSITIONS_MM
        ),
    )
    area = shared.CASE_CAVITY_OUTLINE_MM.grown(-1.0)
    columns, rows = (int(side / FLOOR_GRID_MM) + 1 for side in area.size_mm)
    points = (
        (area.x0 + column * FLOOR_GRID_MM, area.y0 + row * FLOOR_GRID_MM)
        for column, row in product(range(columns), range(rows))
    )
    return lines(
        "floor",
        Axis.Z,
        (
            point
            for point in points
            if all(gap(Circle(*point, EDGE_MM), feature) > 0.0 for feature in features)
        ),
        (FLOOR,),
    )


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class CaseShellTest(unittest.TestCase):
    case: ClassVar[PartProbe]

    @classmethod
    def setUpClass(cls) -> None:
        from cad.board.tests.blender.part_probe import PartProbe, printed_part

        cls.case = PartProbe(printed_part(BoardCase()))

    def test_every_face_of_the_case_has_its_colour(self) -> None:
        self.assertRegex(
            " ".join(self.case.colours), r"^Graphite printable case[.\d]*$"
        )

    def test_the_case_is_one_closed_printable_solid(self) -> None:
        from cad.harness.base.blender import validation
        from cad.harness.base.blender.modeling import Prism

        validation.validate_fdm_part(self.case.part, BoardCase.build_volume_mm)
        # A boss cut off above the floor would print as spaghetti.
        x, y = shared.PCB_SUPPORT_POSITIONS_MM[0]
        cut = Prism(Rect.centred((x, y), (10.0, 10.0)), (FLOOR[1], FLOOR[1] + 1.0))
        with (
            self.case.with_hole(cut) as broken,
            self.assertRaisesRegex(RuntimeError, "2 separate shells"),
        ):
            validation.validate_fdm_part(broken.part, BoardCase.build_volume_mm)

    def test_a_changed_layout_still_gives_a_closed_solid(self) -> None:
        """The case must not come out whole only by luck with today's positions."""
        import bpy

        from cad.harness.base.blender import modeling, validation

        collection = modeling.new_collection("Native_Changed_Case")
        self.addCleanup(bpy.data.collections.remove, collection)
        for name in FEATURE_LISTS:
            fewer = cast(tuple[object, ...], getattr(shared, name))[1:]
            with self.subTest(without_the_first_of=name):
                with patch.object(shared, name, fewer):
                    (part,) = BoardCase().build(collection, collection, {})
                self.addCleanup(bpy.data.objects.remove, part, do_unlink=True)
                validation.validate_fdm_part(part, BoardCase.build_volume_mm)

    def test_the_outside_has_the_declared_size_and_place(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        self.assertEqual(self._outside_faults(self.case), [])
        lump = Prism(Rect.centred((OUTSIDE.x1, 0.0), (0.2, 5.0)), (10.0, 15.0))
        with self.case.with_lump(lump) as broken:
            self.assertEqual(self._outside_faults(broken), ["X"])

    @staticmethod
    def _outside_faults(probe: PartProbe) -> list[str]:
        from cad.harness.base.blender import validation

        declared = ((OUTSIDE.x0, OUTSIDE.x1), (OUTSIDE.y0, OUTSIDE.y1), RIM)
        return [
            axis.name
            for axis, measured, wanted in zip(
                Axis, validation.world_aabb(probe.part), declared, strict=True
            )
            if max(abs(measured[0] - wanted[0]), abs(measured[1] - wanted[1])) > EDGE_MM
        ]

    def test_the_only_ways_through_the_shell_are_the_declared_openings(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        rocker = usb = hatch = 1
        openings = (
            rocker
            + usb
            + hatch
            + len(shared.CASE_OUTLET_SLOTS_X_MM)
            + len(shared.CASE_VENTS_MM)
            + len(shared.SCREEN_POST_POSITIONS_MM)
        )
        self.assertEqual(self.case.ways_through, openings)
        stray = Prism(Circle(PLAIN_X_MM, PLAIN_Y_MM, 1.0), (-1.0, FLOOR[1] + 1.0))
        with self.case.with_hole(stray) as broken:
            self.assertEqual(broken.ways_through, openings + 1)

    def test_walls_ledge_and_shelf_have_their_thickness_on_every_side(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = (*wall_sections(), *step_sections())
        self.assertEqual(self.case.faults(sections), {})
        cavity = shared.CASE_CAVITY_OUTLINE_MM
        thin_wall = Prism(
            Rect(cavity.x1 - 1.0, cavity.x1 + 0.1, 90.0, 110.0), (5.0, 20.0)
        )
        with self.case.with_hole(thin_wall) as broken:
            self.assertEqual(set(broken.faults(sections)), {"cavity"})
        low_ledge = Prism(
            Rect(cavity.x1 - 1.0, cavity.x1 + 2.0, 90.0, 110.0),
            (LEDGE[1] - 0.1, LEDGE[1] + 0.1),
        )
        with self.case.with_hole(low_ledge) as broken:
            self.assertEqual(set(broken.faults(sections)), {"ledge"})

    def test_corners_and_level_edges_have_the_declared_shape(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = (*corner_sections(), *end_sections())
        self.assertEqual(self.case.faults(sections), {})
        square_corner = Prism(
            Rect(OUTSIDE.x1 - 2.0, OUTSIDE.x1, OUTSIDE.y1 - 2.0, OUTSIDE.y1), RIM
        )
        with self.case.with_lump(square_corner) as broken:
            self.assertEqual(set(broken.faults(sections)), {"outer corner"})
        worn_rim = Prism(
            Rect(OUTSIDE.x1 - 1.0, OUTSIDE.x1 + 1.0, 90.0, 110.0),
            (RIM[1] - 0.2, RIM[1] + 1.0),
        )
        with self.case.with_hole(worn_rim) as broken:
            self.assertEqual(set(broken.faults(sections)), {"top edge"})

    def test_the_floor_is_whole_and_even_between_its_features(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(floor_sections())
        self.assertGreater(len(sections), 1_000)
        self.assertEqual(self.case.faults(sections), {})
        dent = Prism(Rect.centred((15.0, -100.0), (11.0, 11.0)), (2.9, 4.0))
        with self.case.with_hole(dent) as broken:
            self.assertEqual(set(broken.faults(sections)), {"floor"})
