"""Copper sizes that no package can have are refused where they are declared."""

import math
import unittest
from collections.abc import Callable

from .escape import PackageRouting


class PackageRoutingTest(unittest.TestCase):
    def test_a_size_that_cannot_be_drawn_is_refused(self) -> None:
        cases: tuple[tuple[Callable[[], PackageRouting], str], ...] = (
            (lambda: PackageRouting(power_width_mm=0), "width"),
            (lambda: PackageRouting(power_width_mm=math.inf), "width"),
            (lambda: PackageRouting(signal_mm=-1), "escapes"),
            (lambda: PackageRouting(power_by_pin=(("1", math.nan),)), "escapes"),
        )
        for declare, reason in cases:
            with self.subTest(reason), self.assertRaisesRegex(ValueError, reason):
                declare()

    def test_only_an_odd_row_of_vias_has_a_middle_for_the_stub(self) -> None:
        for count in (0, 2):
            with self.subTest(count), self.assertRaisesRegex(ValueError, "odd"):
                PackageRouting(power_via_count=count)


if __name__ == "__main__":
    unittest.main()
