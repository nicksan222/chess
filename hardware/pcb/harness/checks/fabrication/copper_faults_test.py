"""Mistakes in the copper files of a small real export are noticed, each by its own words.

The export itself passes. The numbers in the comments are places on the sample board.
"""

import unittest

from pcb.harness.base.pcbnew.render.bom_test import Nets

from .sample_files_test import sample_board
from .spoiled_files_test import (
    BOTTOM,
    GROUND,
    POWER,
    TOP,
    Faults,
    SpoiledFiles,
    exchanged,
    replaced,
)

COPPER_FAULTS: Faults = {
    "ground plane is not filled": (
        replaced(GROUND, r"G36\*.*?G37\*", ""),
        "In1_Cu.gbr: has 0 filled areas of GND instead of 1",
    ),
    "inner planes are exchanged": (
        exchanged(GROUND, POWER),
        r"In1_Cu.gbr: has 1 filled areas of \+5V instead of 0",
    ),
    "plane covers a corner only": (
        replaced(
            GROUND,
            r"G36\*.*?G37\*",
            "G36*X2000000Y-11000000D02*X12000000Y-11000000D01*X12000000Y-3000000D01*"
            "X2000000Y-3000000D01*X2000000Y-11000000D01*G37*",
        ),
        "an area of GND covers 80 mm2, less than 2000 mm2",
    ),
    "outer faces are exchanged": (
        exchanged(TOP, BOTTOM),
        "F_Cu.gbr: nothing at R1.1",
    ),
    "underside is mirrored": (
        replaced(BOTTOM, r"\nX(\d+)Y", r"\nX-\1Y"),
        "B_Cu.gbr: nothing at R3.1",
    ),
    "track is missing": (
        replaced(TOP, r"X9500000Y-11000000D02\*\nX9500000Y-12200000D01\*", ""),
        r"^\+5V is in 2 pieces: R1.1 on the smallest$",
    ),
    "track only just touches its pad": (
        # The pad ends at -11.5 mm and the round end of the track starts at -11.48 mm.
        replaced(TOP, "X9500000Y-11000000D02", "X9500000Y-11630000D02"),
        r"^\+5V is in 2 pieces but for joints narrower than 0.09 mm: R1.1 on the",
    ),
    "track lost some of its width": (
        replaced(TOP, r"%ADD15C,0.300000", "%ADD15C,0.250000"),
        r"F_Cu.gbr: does not draw the track from .*, 0.300 mm wide",
    ),
    "track crosses its place": (
        # Both have their middle at (9.5, 11.6) mm.
        replaced(
            TOP,
            r"X9500000Y-11000000D02\*\nX9500000Y-12200000D01",
            "X8900000Y-11600000D02*X10100000Y-11600000D01",
        ),
        r"F_Cu.gbr: does not draw the track from \(9.500, 11.000\) mm",
    ),
    "track is thinner than the shop can make it": (
        replaced(TOP, r"%ADD15C,0.300000", "%ADD15C,0.080000"),
        r"\+5V is in \d pieces but for joints narrower than 0.09 mm",
    ),
    "track is much too wide": (
        replaced(TOP, r"%ADD15C,0.300000", "%ADD15C,3.000000"),
        r"these nets touch: \+5V, GND",
    ),
    "track passes a foreign pad too closely": (
        # The pad R1.2 ends at x = 10.5 mm, and the track of 0.3 mm starts at 10.6 mm.
        replaced(
            TOP,
            r"X9500000Y-11000000D02\*",
            "X9500000Y-11000000D02*X10750000Y-11000000D01*X10750000Y-8800000D01*"
            "X9500000Y-11000000D02*",
        ),
        r"only 0.100 mm between .* at \(10.000, 9.000\) mm in sample-F_Cu",
    ),
    "copper comes too close to the outer edge": (
        replaced(TOP, "D15\\*", "D15*X300000Y-30000000D02*X300000Y-31000000D01*"),
        r"the line at \(0.300, 30.000\) mm is 0.150 mm from an edge",
    ),
    "copper comes too close to an opening": (
        # The opening starts at x = 6 mm.
        replaced(TOP, "D15\\*", "D15*X5700000Y-44000000D02*X5700000Y-46000000D01*"),
        r"the line at \(5.700, 44.000\) mm is 0.150 mm from an edge",
    ),
    "copper belongs to nobody": (
        replaced(TOP, "D15\\*", "D15*X2000000Y-30000000D02*X4000000Y-30000000D01*"),
        r"F_Cu.gbr: nobody wants the line from \(2.000, 30.000\) mm to \(4.000, 30.000\)",
    ),
    "pad belongs to nobody": (
        replaced(TOP, "D13\\*", "D13*X2000000Y-30000000D03*"),
        r"F_Cu.gbr: nobody wants what is at \(2.000, 30.000\) mm",
    ),
    "surface pads are too small": (
        replaced(TOP, "R,1.000000X1.000000", "R,1.000000X0.800000"),
        "F_Cu.gbr: R1.1 is 1.000 x 0.800 mm, not 1.000 x 1.000 mm",
    ),
    "surface pads are round": (
        replaced(TOP, "R,1.000000X1.000000", "C,1.000000"),
        "F_Cu.gbr: R1.1 has another shape in its 1.000 x 1.000 mm",
    ),
    "via has a thin ring on one layer": (
        replaced(GROUND, "%ADD12C,0.600000", "%ADD12C,0.400000"),
        r"In1_Cu.gbr: the via at .* is 0.400 x 0.400 mm, not 0.600 x 0.600 mm",
    ),
}


class CopperFaultsTest(SpoiledFiles):
    def test_files_as_kicad_writes_them_pass(self) -> None:
        comparison = self.spoiled()
        self.assertEqual(comparison.findings, ())
        # Four legs of a plug, two of a socket, eleven surface contacts and an open one.
        self.assertRegex(
            comparison.summary, r"^18 pads on 3 pieces of copper for 3 nets"
        )

    def test_every_mistake_in_the_copper_is_noticed(self) -> None:
        self.assert_all_noticed(COPPER_FAULTS)

    def test_connection_that_the_files_lack_is_noticed(self) -> None:
        """The circuit wants ground on the pin that this board left open."""
        findings = self.spoiled(circuit=sample_board(spare=Nets.GROUND)).findings
        self.assertEqual(findings, ("GND is in 2 pieces: J4.2 on the smallest",))


if __name__ == "__main__":
    unittest.main()
