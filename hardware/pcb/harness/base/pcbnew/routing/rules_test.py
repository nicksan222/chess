"""The router's copper sizes must follow the rule areas exactly as KiCad does."""

from __future__ import annotations

import importlib.util
import unittest
from dataclasses import replace
from typing import TYPE_CHECKING

from pcb.harness import BoardOutline, Point
from pcb.harness.base.pcbnew.design_rules import RuleArea

from .settings import RoutingSettings

if TYPE_CHECKING:
    import pcbnew

    from .rules import CopperRules

BOARD = RoutingSettings()
OUTLINE = BoardOutline(40, 20)
STRIP = RuleArea("Strip", (0, -8, 18, 8), 0.2, 0.2, 0.6, 0.3)
CONNECTOR = RuleArea("Connector", (10, 0, 16, 6), 0.15, 0.16, 0.5, 0.25)


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class CopperRulesTest(unittest.TestCase):
    def rules(self, *areas: RuleArea) -> CopperRules:
        from .rules import CopperRules

        return CopperRules.on_page(BOARD, areas or (STRIP, CONNECTOR), OUTLINE)

    def width(
        self,
        start: tuple[float, float],
        end: tuple[float, float],
        net: RoutingSettings = BOARD,
    ) -> float:
        sizes = self.rules().for_track(net, self.at(*start), self.at(*end))
        return sizes.track_width_mm

    @staticmethod
    def at(x: float, y: float) -> pcbnew.VECTOR2I:
        from ..render.units import native_point

        return native_point(Point(x, y), OUTLINE)

    def test_an_area_is_placed_on_the_page_with_y_downward(self) -> None:
        (strip,) = self.rules(STRIP).areas
        self.assertEqual(strip.box, (20_000_000, 2_000_000, 38_000_000, 18_000_000))

    def test_an_area_off_the_board_is_not_followed(self) -> None:
        with self.assertRaisesRegex(ValueError, "Strip reaches past the board"):
            self.rules(replace(STRIP, area=(0, 32, 18, 48)))

    def test_a_track_takes_the_width_of_the_area_that_encloses_it(self) -> None:
        self.assertEqual(self.width((2, -4), (8, -4)), 0.2)
        self.assertEqual(self.width((11, 3), (15, 3)), 0.15)

    def test_a_track_across_a_border_keeps_the_wider_rule(self) -> None:
        self.assertEqual(self.width((-2, -4), (8, -4)), 0.31)
        self.assertEqual(self.width((9, 3), (15, 3)), 0.2)

    def test_the_whole_width_must_be_inside(self) -> None:
        """The centre line alone is not enough: KiCad looks at the copper."""
        self.assertEqual(self.width((2, -7.88), (8, -7.88)), 0.2)
        self.assertEqual(self.width((2, -7.92), (8, -7.92)), 0.31)

    def test_copper_that_only_touches_the_border_is_not_inside(self) -> None:
        """`test_a_slanted_track_may_not_touch_the_border` shows KiCad's reason."""
        self.assertEqual(self.width((2, -7.899), (8, -7.899)), 0.31)

    def test_a_deliberately_wide_net_keeps_its_width(self) -> None:
        wide = replace(BOARD, track_width_mm=1.0)
        self.assertEqual(self.width((2, -4), (8, -4), wide), 1.0)

    def test_a_via_takes_the_sizes_of_its_area(self) -> None:
        rules = self.rules()
        for at, diameter, drill in (
            ((-5, 0), 0.9, 0.4),
            ((5, 0), 0.6, 0.3),
            ((13, 3), 0.5, 0.25),
            # 0.2 mm from the connector's border the via belongs to the strip.
            ((10.2, 3), 0.6, 0.3),
        ):
            with self.subTest(at=at):
                sizes = rules.for_via(BOARD, self.at(*at))
                self.assertEqual(
                    (sizes.via_diameter_mm, sizes.via_drill_mm), (diameter, drill)
                )

    def test_a_via_settles_where_its_own_size_puts_it(self) -> None:
        """A stub is long enough for its via, and the via decides the area."""

        def end(diameter: float) -> pcbnew.VECTOR2I:
            return self.at(-0.05 + diameter, -4)

        at, sizes = self.rules().settle_via(BOARD, end)
        self.assertEqual((at, sizes.via_diameter_mm), (end(0.6), 0.6))
        # This stub points away from the area, so the board's via has to do.
        at, sizes = self.rules().settle_via(BOARD, lambda size: self.at(-size, -4))
        self.assertEqual((at, sizes.via_diameter_mm), (self.at(-0.9, -4), 0.9))

    def test_two_items_share_a_gap_only_if_both_are_inside(self) -> None:
        from .rules import Box

        def box(x: float, y: float) -> Box:
            near, far = self.at(x, y + 0.2), self.at(x + 0.2, y)
            return near.x, near.y, far.x, far.y

        rules = self.rules()
        for first, second, gap in (
            (box(2, 0), box(3, 0), 0.2),
            (box(-1, 0), box(1, 0), 0.3),
            (box(11, 3), box(12, 3), 0.16),
            (box(9, 3), box(11, 3), 0.2),
        ):
            with self.subTest(first=first, second=second):
                self.assertEqual(rules.gap_mm(first, second), gap)
                self.assertEqual(rules.gap_mm(second, first), gap)

    def test_the_area_declared_last_wins(self) -> None:
        start, end = self.at(11, 3), self.at(15, 3)
        for areas, width in (((STRIP, CONNECTOR), 0.15), ((CONNECTOR, STRIP), 0.2)):
            with self.subTest(last=areas[-1].name):
                sizes = self.rules(*areas).for_track(BOARD, start, end)
                self.assertEqual(sizes.track_width_mm, width)

    def test_an_obstacle_outside_the_area_keeps_the_boards_gap(self) -> None:
        import pcbnew

        board = pcbnew.BOARD()
        rules = self.rules()
        strip, connector = rules.areas

        def gap(x: float, attribute: int = pcbnew.PAD_ATTRIB_SMD) -> tuple[float, ...]:
            footprint = pcbnew.FOOTPRINT(board)
            board.Add(footprint)
            pad = pcbnew.PAD(footprint)
            footprint.Add(pad)
            pad.SetAttribute(attribute)
            pad.SetSize(pcbnew.VECTOR2I(pcbnew.FromMM(0.5), pcbnew.FromMM(0.5)))
            pad.SetPosition(self.at(x, 3))
            return tuple(
                rules.beside(BOARD, area, pad).clearance_mm
                for area in (strip, connector)
            )

        self.assertEqual(gap(13), (0.2, 0.16))
        # In the strip but not in the connector's area: the strip's gap holds.
        self.assertEqual(gap(5), (0.2, 0.2))
        self.assertEqual(gap(-5), (0.3, 0.3))
        self.assertEqual(gap(13, pcbnew.PAD_ATTRIB_NPTH), (0.3, 0.3))


if __name__ == "__main__":
    unittest.main()
