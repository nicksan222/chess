"""A gap between two nets is measured between copper, and named by a place to look at."""

import unittest

from .gerber import GerberFile, Item, Kind
from .shapes import Shape
from .wiring import Wiring


class WiringTest(unittest.TestCase):
    def test_gap_beside_a_plane_is_named_by_the_pad_and_not_by_the_hole(self) -> None:
        plane = Shape.area([(0, 0), (2, 0), (2, 2), (0, 2)])
        file = GerberFile(
            "In1_Cu.gbr",
            "",
            (
                Item(Kind.AREA, (0, 0), plane),
                Item(Kind.FLASH, (3, 1), Shape.disc((3, 1), 1.5)),
            ),
        )
        # The hole in the pad is within reach of the plane too.
        wiring = Wiring.read([file], [Shape.disc((3, 1), 0.5)], {}, reach_mm=1)
        (gap,) = wiring.gaps()
        self.assertEqual((gap.at, gap.millimetres), ((3, 1), 0.25))
        self.assertRegex(
            str(gap), r"^0.250 mm between .* at \(3.000, -1.000\) mm in In1"
        )


if __name__ == "__main__":
    unittest.main()
