"""What stands on the case floor, and the holes for inserts and screws."""

from __future__ import annotations

import sys
import unittest
from collections.abc import Iterator
from typing import TYPE_CHECKING, ClassVar, NamedTuple

from cad.board.tests.blender.sections import (
    EDGE_MM,
    Axis,
    Section,
    inner_points,
    lines,
    outer_points,
)
from cad.components.printable.board_case import BoardCase
from shared import dimensions as shared
from shared.components.threaded_insert import INSERT_MIN_WALL_MM
from shared.dimensions import Circle, Rect
from shared.dimensions.shapes import Span

if TYPE_CHECKING:
    from cad.board.tests.blender.part_probe import PartProbe

FLOOR_TOP_MM = shared.CASE_FLOOR_MM
# Lines that look down at the supports start inside the floor: some feet lie under bosses.
ABOVE_FLOOR = (FLOOR_TOP_MM - 1.0, shared.CASE_HEIGHT_MM)
INSERT_RADIUS_MM = shared.CASE_INSERT_HOLE_DIAMETER_MM / 2.0
INSERT_DEPTH_MM = shared.CASE_INSERT_HOLE_DEPTH_MM


def boss_sections() -> Iterator[Section]:
    """Every boss carries the board: round, solid from the floor up, at its place."""
    for x, y in shared.PCB_SUPPORT_POSITIONS_MM:
        name = f"boss ({x:g}, {y:g})"
        boss = Circle(x, y, shared.PCB_SUPPORT_BOSS_DIAMETER_MM / 2.0)
        # The first point is the middle, where the insert goes.
        yield from lines(
            name,
            Axis.Z,
            inner_points(boss)[1:],
            ((0.0, shared.PCB_UNDERSIDE_Z_MM),),
            ABOVE_FLOOR,
        )
        yield from lines(
            name, Axis.Z, outer_points(boss), ((0.0, FLOOR_TOP_MM),), ABOVE_FLOOR
        )


class InsertHole(NamedTuple):
    """One blind hole: its middle, its height range and which end of it is closed."""

    x: float
    y: float
    z_mm: Span
    closed_end_mm: float


def insert_holes() -> dict[str, InsertHole]:
    """Only the hatch takes its inserts from below."""
    holes: dict[str, InsertHole] = {}
    for kind, points, opening in (
        ("board", shared.PCB_SUPPORT_POSITIONS_MM, shared.PCB_UNDERSIDE_Z_MM),
        ("screen", shared.SCREEN_POST_POSITIONS_MM, shared.SCREEN_POST_TOP_Z_MM),
        (
            "plate",
            shared.TILE_PLATE_SCREW_POSITIONS_MM,
            shared.TILE_PLATE_UNDERSIDE_Z_MM,
        ),
    ):
        closed = opening - INSERT_DEPTH_MM
        for x, y in points:
            holes[f"{kind} insert ({x:g}, {y:g})"] = InsertHole(
                x, y, (closed, opening), closed
            )
    for x, y in shared.CASE_HATCH_SCREW_POSITIONS_MM:
        holes[f"hatch insert ({x:g}, {y:g})"] = InsertHole(
            x, y, (0.0, INSERT_DEPTH_MM), INSERT_DEPTH_MM
        )
    return holes


def insert_sections() -> Iterator[Section]:
    """Each hole is open, round, as deep as declared and has a full wall around it."""
    reach = INSERT_RADIUS_MM + INSERT_MIN_WALL_MM - EDGE_MM
    for name, (x, y, (bottom, top), closed_end) in insert_holes().items():
        for z in (bottom + EDGE_MM, top - EDGE_MM):
            for axis, middle, at in ((Axis.X, x, (y, z)), (Axis.Y, y, (x, z))):
                around = (middle - reach, middle + reach)
                left = (around[0], middle - INSERT_RADIUS_MM)
                right = (middle + INSERT_RADIUS_MM, around[1])
                yield Section(name, axis, at, (left, right), around)
        behind = (bottom - 1.0, bottom) if closed_end == bottom else (top, top + 1.0)
        yield Section(name, Axis.Z, (x, y), (behind,), (bottom - 1.0, top + 1.0))


def post_sections() -> Iterator[Section]:
    """Each screen post: wide base, slender post and, from above, the hole of its insert."""
    floor, base_top = (0.0, FLOOR_TOP_MM), (0.0, shared.SCREEN_POST_BASE_TOP_Z_MM)
    top = shared.SCREEN_POST_TOP_Z_MM
    post, under_hole = (0.0, top), (0.0, top - INSERT_DEPTH_MM)
    # From the outside in: what a line meets between one diameter and the next.
    steps = (
        (shared.SCREEN_POST_BASE_DIAMETER_MM, floor, base_top),
        (shared.SCREEN_POST_DIAMETER_MM, base_top, post),
        (shared.CASE_INSERT_HOLE_DIAMETER_MM, post, under_hole),
    )
    for x, y in shared.SCREEN_POST_POSITIONS_MM:
        name = f"screen post ({x:.1f}, {y:.1f})"
        for diameter, outside, inside in steps:
            edge = Circle(x, y, diameter / 2.0)
            yield from lines(name, Axis.Z, outer_points(edge), (outside,))
            # The middle lies inside the innermost circle only.
            within = inner_points(edge)[0 if inside is under_hole else 1 :]
            yield from lines(name, Axis.Z, within, (inside,))


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class CaseSupportsTest(unittest.TestCase):
    case: ClassVar[PartProbe]

    @classmethod
    def setUpClass(cls) -> None:
        from cad.board.tests.blender.part_probe import PartProbe, printed_part

        cls.case = PartProbe(printed_part(BoardCase()))

    def test_every_boss_stands_solid_on_the_floor_and_ends_under_the_board(
        self,
    ) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(boss_sections())
        self.assertEqual(self.case.faults(sections), {})
        x, y = shared.PCB_SUPPORT_POSITIONS_MM[0]
        around = Rect.centred((x, y), (10.0, 10.0))
        name = f"boss ({x:g}, {y:g})"
        floating = Prism(around, (FLOOR_TOP_MM, FLOOR_TOP_MM + 0.5))
        with self.case.with_hole(floating) as broken:
            self.assertEqual(set(broken.faults(sections)), {name})
        wide = Prism(Circle(x, y, 4.5), (FLOOR_TOP_MM - 1.0, 10.0))
        with self.case.with_lump(wide) as broken:
            self.assertEqual(set(broken.faults(sections)), {name})

    def test_every_insert_hole_is_open_round_and_deep_enough(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        holes = insert_holes()
        self.assertEqual(
            len(holes),
            len(shared.PCB_SUPPORT_POSITIONS_MM)
            + len(shared.SCREEN_POST_POSITIONS_MM)
            + len(shared.TILE_PLATE_SCREW_POSITIONS_MM)
            + len(shared.CASE_HATCH_SCREW_POSITIONS_MM),
        )
        sections = tuple(insert_sections())
        self.assertEqual(self.case.faults(sections), {})
        for kind in ("board", "screen", "plate", "hatch"):
            name = next(name for name in holes if name.startswith(kind))
            x, y, z_mm, closed_end = holes[name]
            with self.subTest(kind=kind):
                shallow = Prism(
                    Circle(x, y, INSERT_RADIUS_MM + 0.5),
                    (closed_end - 1.0, closed_end + 1.0),
                )
                with self.case.with_lump(shallow) as broken:
                    self.assertEqual(set(broken.faults(sections)), {name})
                moved = Prism(Circle(x + 0.3, y, INSERT_RADIUS_MM), z_mm)
                with self.case.with_hole(moved) as broken:
                    self.assertEqual(set(broken.faults(sections)), {name})

    def test_every_screen_post_is_closed_below_and_takes_its_screw_from_above(
        self,
    ) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(post_sections())
        self.assertEqual(self.case.faults(sections), {})
        x, y = shared.SCREEN_POST_POSITIONS_MM[0]
        name = f"screen post ({x:.1f}, {y:.1f})"
        top = shared.SCREEN_POST_TOP_Z_MM
        blocked = Prism(Circle(x, y, 2.5), (18.0, 18.5))
        with self.case.with_lump(blocked) as broken:
            self.assertEqual(set(broken.faults(sections)), {name})
        for fault, damage in (
            ("a hole through the floor", Prism(Circle(x, y, 1.6), (-1.0, 17.0))),
            ("too short", Prism(Circle(x, y, 5.0), (top - 0.2, top + 1.0))),
        ):
            with (
                self.subTest(fault=fault),
                self.case.with_hole(damage) as broken,
            ):
                self.assertEqual(set(broken.faults(sections)), {name})
