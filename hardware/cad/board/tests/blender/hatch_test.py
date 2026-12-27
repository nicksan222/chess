"""The hatch cover: a flat plate that closes the card hatch with two screws."""

from __future__ import annotations

import sys
import unittest
from collections.abc import Iterator
from itertools import product
from typing import TYPE_CHECKING, ClassVar

from cad.board.tests.blender.sections import (
    EDGE_MM,
    Axis,
    Section,
    inner_points,
    lines,
    outer_points,
)
from cad.components.printable.hatch_cover import HatchCover
from shared import dimensions as shared
from shared.components.rubber_foot import (
    RUBBER_FOOT_DIAMETER_MM,
    RUBBER_FOOT_HEIGHT_MM,
)
from shared.dimensions import Circle, Rect

if TYPE_CHECKING:
    from cad.board.tests.blender.part_probe import PartProbe
    from cad.harness.base.blender.modeling import Prism

OUTLINE = shared.CASE_HATCH_COVER_MM
SOLID = (-shared.CASE_HATCH_COVER_THICKNESS_MM, 0.0)
SCREW_HOLES = tuple(
    Circle(x, y, shared.CASE_HATCH_SCREW_HOLE_DIAMETER_MM / 2.0)
    for x, y in shared.CASE_HATCH_SCREW_POSITIONS_MM
)


def cover_sections() -> Iterator[Section]:
    """Whole over the opening, open at the screws, round at the four corners."""
    opening = shared.CASE_HATCH_OPENING_MM
    yield from lines("cover", Axis.Z, inner_points(opening), (SOLID,))
    yield from lines("cover", Axis.Z, outer_points(opening), (SOLID,))
    for hole in SCREW_HOLES:
        name = f"screw hole ({hole.x:g}, {hole.y:g})"
        yield from lines(name, Axis.Z, inner_points(hole), ())
        yield from lines(name, Axis.Z, outer_points(hole), (SOLID,))
    inner = OUTLINE.grown(-EDGE_MM)
    corners = tuple(product((inner.x0, inner.x1), (inner.y0, inner.y1)))
    yield from lines("corner", Axis.Z, corners, ())


@unittest.skipUnless("bpy" in sys.modules, "Executed by the Blender generation worker")
class HatchTest(unittest.TestCase):
    cover: ClassVar[PartProbe]

    @classmethod
    def setUpClass(cls) -> None:
        from cad.board.tests.blender.part_probe import PartProbe, printed_part

        cls.cover = PartProbe(printed_part(HatchCover()))

    def test_every_face_of_the_cover_has_its_colour(self) -> None:
        self.assertRegex(" ".join(self.cover.colours), r"^Graphite hatch cover[.\d]*$")

    def test_the_cover_is_one_closed_printable_solid(self) -> None:
        from cad.harness.base.blender import validation
        from cad.harness.base.blender.modeling import Prism

        validation.validate_fdm_part(self.cover.part, HatchCover.build_volume_mm)
        self.assertEqual(self.cover.ways_through, len(SCREW_HOLES))
        x, y = OUTLINE.centre_mm
        sawn = Prism(Rect.centred((x, y), (100.0, 1.0)), (-5.0, 5.0))
        with (
            self.cover.with_hole(sawn) as broken,
            self.assertRaisesRegex(RuntimeError, "2 separate shells"),
        ):
            validation.validate_fdm_part(broken.part, HatchCover.build_volume_mm)

    def test_the_cover_lies_flat_under_the_floor_at_its_place(self) -> None:
        from cad.harness.base.blender import validation
        from cad.harness.base.blender.modeling import Prism

        declared = ((OUTLINE.x0, OUTLINE.x1), (OUTLINE.y0, OUTLINE.y1), SOLID)

        def largest_error(probe: PartProbe) -> float:
            return max(
                abs(measured - wanted)
                for pair in zip(
                    validation.world_aabb(probe.part), declared, strict=True
                )
                for measured, wanted in zip(*pair, strict=True)
            )

        self.assertLess(largest_error(self.cover), EDGE_MM)
        burr = Prism(Circle(*OUTLINE.centre_mm, 1.0), (-1.0, 0.1))
        with self.cover.with_lump(burr) as broken:
            self.assertGreater(largest_error(broken), EDGE_MM)

    def test_the_cover_closes_the_hatch_and_leaves_its_screws_through(self) -> None:
        from cad.harness.base.blender.modeling import Prism

        sections = tuple(cover_sections())
        self.assertEqual(self.cover.faults(sections), {})
        hole = SCREW_HOLES[0]
        film = Prism(Circle(hole.x, hole.y, hole.radius + 0.5), (-1.5, -1.0))
        with self.cover.with_lump(film) as broken:
            self.assertEqual(
                set(broken.faults(sections)),
                {f"screw hole ({hole.x:g}, {hole.y:g})"},
            )
        dent = Prism(Circle(*shared.CASE_HATCH_OPENING_MM.centre_mm, 2.0), (-0.5, 1.0))
        with self.cover.with_hole(dent) as broken:
            self.assertEqual(set(broken.faults(sections)), {"cover"})

    def test_the_cover_clears_the_feet_beside_it(self) -> None:
        for x, y in shared.CASE_FOOT_POSITIONS_MM:
            with self.subTest(foot=(x, y)):
                self.assertFalse(self.cover.touches(_foot(x, y, air=0.5)))
        x, y = max(shared.CASE_FOOT_POSITIONS_MM, key=lambda foot: foot[0] - foot[1])
        self.assertTrue(self.cover.touches(_foot(x, y + 2.0, air=0.0)))


def _foot(x: float, y: float, *, air: float) -> Prism:
    """A rubber foot under the floor, with air around it."""
    from cad.harness.base.blender.modeling import Prism

    radius = RUBBER_FOOT_DIAMETER_MM / 2.0 + air
    return Prism(Circle(x, y, radius), (-RUBBER_FOOT_HEIGHT_MM, 0.0))
