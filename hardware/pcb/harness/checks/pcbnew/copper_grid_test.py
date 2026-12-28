"""Shapes of known size must cover the grid by exactly that size."""

import importlib.util
import math
import unittest
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pcbnew

    from .copper_grid import CopperGrid

MODULES = ("numpy", "pcbnew")


def polygon(*points: tuple[float, float]) -> "pcbnew.SHAPE_POLY_SET":
    import pcbnew

    shape = pcbnew.SHAPE_POLY_SET()
    shape.NewOutline()
    for x, y in points:
        shape.Append(pcbnew.FromMM(x), pcbnew.FromMM(y))
    return shape


def box(
    left: float, top: float, right: float, bottom: float
) -> "pcbnew.SHAPE_POLY_SET":
    return polygon((left, top), (right, top), (right, bottom), (left, bottom))


@unittest.skipUnless(
    all(map(importlib.util.find_spec, MODULES)), "KiCad and NumPy modules required"
)
class CopperGridTest(unittest.TestCase):
    @staticmethod
    def grid() -> "CopperGrid":
        """Three rows of four cells of a millimetre, from the origin."""
        from .copper_grid import CopperGrid

        return CopperGrid(0, 0, 1_000_000, 3, 4)

    def test_borders_count_by_their_covered_length(self) -> None:
        import numpy as np

        # From (0.5, 0.25) to (2.5, 1.75), so that no edge lies on a border.
        copper = box(0.5, 0.25, 2.5, 1.75)
        np.testing.assert_allclose(
            self.grid().across(copper), [[0.75, 0.75, 0], [0.75, 0.75, 0], [0, 0, 0]]
        )
        np.testing.assert_allclose(
            self.grid().down(copper), [[0.5, 1, 0.5, 0], [0, 0, 0, 0]]
        )
        np.testing.assert_allclose(
            self.grid().area(copper),
            [[0.375, 0.75, 0.375, 0], [0.375, 0.75, 0.375, 0], [0, 0, 0, 0]],
        )

    def test_the_direction_of_an_outline_does_not_matter(self) -> None:
        import numpy as np

        one_way = polygon((0.5, 0.2), (3.5, 0.2), (2, 2.8))
        other_way = polygon((2, 2.8), (3.5, 0.2), (0.5, 0.2))
        for measure in (self.grid().across, self.grid().down, self.grid().area):
            with self.subTest(measure=measure.__name__):
                self.assertGreater(float(np.sum(measure(one_way))), 1)
                np.testing.assert_allclose(measure(one_way), measure(other_way))

    def test_a_hole_is_no_copper(self) -> None:
        import numpy as np

        copper = box(0, 0, 4, 3)
        copper.BooleanSubtract(box(0.5, 0.5, 3.5, 2.5))
        self.assertEqual(copper.HoleCount(0), 1)
        np.testing.assert_allclose(
            self.grid().across(copper), [[0.5] * 3, [0] * 3, [0.5] * 3]
        )
        self.assertAlmostEqual(float(np.sum(self.grid().area(copper))), 12 - 6)

    def test_a_slanted_strip_keeps_its_width(self) -> None:
        """A strip at 45 degrees cuts every line at its width times root two."""
        import numpy as np

        from .copper_grid import CopperGrid

        width = 0.3
        reach = width / math.sqrt(2)
        strip = polygon(
            (0, 0), (reach, 0), (9, 9 - reach), (9, 9), (9 - reach, 9), (0, reach)
        )
        shares = CopperGrid(0, 0, 250_000, 36, 36).across(strip)
        cuts_mm = np.sum(shares, axis=0)[2:-2] * 0.25
        np.testing.assert_allclose(cuts_mm, width * math.sqrt(2), rtol=1e-5)

    def test_a_grid_holds_its_box(self) -> None:
        from .copper_grid import CopperGrid

        copper = box(1, 2, 4.1, 3)
        grid = CopperGrid.over(copper.BBox(), 0.5)
        self.assertEqual((grid.rows, grid.columns), (2, 7))
        self.assertEqual(grid.cell(1_000_000, 2_000_000), (0, 0))
        self.assertEqual(grid.cell(4_100_000, 3_000_000), (1, 6))

    def test_no_copper_covers_nothing(self) -> None:
        import numpy as np
        import pcbnew

        self.assertEqual(float(np.sum(self.grid().across(pcbnew.SHAPE_POLY_SET()))), 0)


if __name__ == "__main__":
    unittest.main()
