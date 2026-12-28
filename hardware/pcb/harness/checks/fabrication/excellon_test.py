"""The reader finds every hole of hand-written drill files, and stops at unknown lines."""

import unittest

from .excellon import Hole, read_drill

FILE = """M48
; DRILL file {KiCad}
; #@! TF.FileFunction,Plated,1,4,PTH
FMAT,2
METRIC
T1C0.300
T2C0.600
%
G90
G05
T1
X1.0Y-2.0
X3.5Y-2.0
T2
X10.0Y-5.0G85X10.0Y-6.1
G05
M30
"""


class ExcellonTest(unittest.TestCase):
    def test_holes_and_slots_have_their_place_and_size(self) -> None:
        first, second, slot = read_drill("PTH.drl", FILE, 4)
        self.assertEqual(first, Hole((1, -2), (1, -2), 0.3, plated=True))
        self.assertEqual((second.centre, second.length_mm), ((3.5, -2), 0.3))
        self.assertEqual((slot.start, slot.end), ((10, -5), (10, -6.1)))
        self.assertAlmostEqual(slot.length_mm, 1.7)
        self.assertAlmostEqual(slot.centre[1], -5.55)

    def test_note_says_whether_the_holes_are_plated(self) -> None:
        bare = FILE.replace("Plated,1,4,PTH", "NonPlated,1,4,NPTH")
        self.assertEqual({hole.plated for hole in read_drill("a", FILE, 4)}, {True})
        self.assertEqual({hole.plated for hole in read_drill("a", bare, 4)}, {False})

    def test_unknown_content_stops_the_reader(self) -> None:
        for name, old, new, message in (
            ("inches", "METRIC", "INCH", "not a complete drill file in millimetres"),
            ("cut off", "M30\n", "", "not a complete drill file"),
            ("without its start", "M48\n", "", "not a complete drill file"),
            ("holes to an inner layer", "Plated,1,4", "Plated,1,2", "join 4 layers"),
            ("holes from an inner layer", "Plated,1,4", "Plated,2,4", "join 4 layers"),
            ("without a note", "; #@! TF", "; TF", "join 4 layers"),
            ("tool that is not defined", "T2\n", "T3\n", "unknown line 'T3'"),
            ("hole before a tool", "%\n", "%\nX0.0Y0.0\n", "unknown line 'X0.0Y0.0'"),
            ("only one coordinate", "X3.5Y-2.0", "X3.5", "unknown line 'X3.5'"),
            ("no decimal point", "X3.5Y-2.0", "X3500Y-2000", "unknown line 'X3500"),
            ("routed slot", "G90", "G90\nG00X1.0Y1.0", "unknown line 'G00X1.0"),
            ("relative places", "G90", "G91", "unknown line 'G91'"),
            ("empty line", "G90", "G90\n", "unknown line ''"),
        ):
            with (
                self.subTest(name),
                self.assertRaisesRegex(ValueError, f"^PTH.drl: .*{message}"),
            ):
                read_drill("PTH.drl", FILE.replace(old, new, 1), 4)


if __name__ == "__main__":
    unittest.main()
