"""The reader finds exactly the copper of hand-written files, and stops at all it cannot read.

The files here are short enough to draw on paper, and no exporter wrote them.
"""

import math
import re
import unittest

from .gerber import Item, Kind, read_gerber
from .shapes import Box

HEADER = "%FSLAX46Y46*%\n%MOMM*%\n%LPD*%\nG01*\n"
ROUND_RECT = """%AMRoundRect*
0 Rectangle with rounded corners*
4,1,4,$2,$3,$4,$5,$6,$7,$8,$9,$2,$3,0*
1,1,$1+$1,$2,$3*
1,1,$1+$1,$4,$5*
1,1,$1+$1,$6,$7*
1,1,$1+$1,$8,$9*
20,1,$1+$1,$2,$3,$4,$5,0*
20,1,$1+$1,$4,$5,$6,$7,0*
20,1,$1+$1,$6,$7,$8,$9,0*
20,1,$1+$1,$8,$9,$2,$3,0*%
"""
CORNERS = "-0.75X0.25X-0.75X-0.25X0.75X-0.25X0.75X0.25"
AREA = "G36*\nX0Y0D02*\nX2000000Y0D01*\nX2000000Y1000000D01*\nX0Y0D01*\nG37*\n"


def drawn(body: str, header: str = HEADER) -> tuple[Item, ...]:
    """What the reader finds in a file with this content."""
    return read_gerber("F_Cu.gbr", f"{header}{body}M02*\n").items


class GerberTest(unittest.TestCase):
    def test_pad_has_the_shape_and_the_place_that_the_file_gives(self) -> None:
        for name, aperture, box, area_mm2 in (
            (
                "circle",
                "%ADD10C,0.500000*%",
                Box(4.75, -7.25, 5.25, -6.75),
                math.pi / 16,
            ),
            ("lying", "%ADD10R,2.000000X1.000000*%", Box(4, -7.5, 6, -6.5), 2),
            ("upright", "%ADD10R,1.000000X2.000000*%", Box(4.5, -8, 5.5, -6), 2),
            # A bar of 1 x 1 mm between two half circles.
            (
                "oblong",
                "%ADD10O,2.000000X1.000000*%",
                Box(4, -7.5, 6, -6.5),
                1 + math.pi / 4,
            ),
            # 1.5 x 0.5 mm, a frame of 0.25 mm around it, and a circle in four parts.
            (
                "rounded rectangle",
                f"{ROUND_RECT}%ADD10RoundRect,0.250000X{CORNERS}X0*%",
                Box(4, -7.5, 6, -6.5),
                0.75 + 4 * 0.25 + math.pi / 16,
            ),
            (
                "triangle",
                "%AMFreePoly0*\n4,1,3,0,0,1,0,0,1,0,0,$1*%\n%ADD10FreePoly0,0.000000*%",
                Box(5, -7, 6, -6),
                0.5,
            ),
        ):
            with self.subTest(name):
                (pad,) = drawn(f"{aperture}\nD10*\nX5000000Y-7000000D03*\n")
                self.assertEqual((pad.kind, pad.at), (Kind.FLASH, (5, -7)))
                self.assertEqual(pad.shape.box(), box)
                self.assertAlmostEqual(pad.shape.area_mm2(), area_mm2)

    def test_track_goes_from_its_start_to_its_end_in_the_width_of_the_pen(self) -> None:
        first, second = drawn(
            "%ADD10C,0.200000*%\nD10*\nX0Y0D02*\nX3000000Y0D01*\nX3000000Y-1000000D01*\n"
        )
        self.assertEqual(first.kind, Kind.LINE)
        self.assertEqual(first.shape.box(), Box(-0.1, -0.1, 3.1, 0.1))
        self.assertEqual(second.shape.corners, ((3, 0), (3, -1)))

    def test_area_is_filled_inside_its_contour(self) -> None:
        (area,) = drawn(AREA)
        self.assertEqual((area.kind, area.shape.area_mm2()), (Kind.AREA, 1))
        self.assertTrue(area.shape.filled)

    def test_arc_bends_the_way_that_the_file_says(self) -> None:
        pen = "%ADD10C,0.100000*%\nD10*\nG75*\nX1000000Y0D02*\n"
        for name, arc, box, length_mm in (
            # Around (0, 0) from the right to the top: a quarter, or the other three.
            ("short", "G03*\nX0Y1000000I-1000000J0D01*\n", (0, 0, 1, 1), math.pi / 2),
            (
                "long",
                "G02*\nX0Y1000000I-1000000J0D01*\n",
                (-1, -1, 1, 1),
                1.5 * math.pi,
            ),
            (
                "circle",
                "G02*\nX1000000Y0I-1000000J0D01*\n",
                (-1, -1, 1, 1),
                2 * math.pi,
            ),
        ):
            with self.subTest(name):
                (item,) = drawn(pen + arc)
                self.assertTrue(item.shape.box().holds(Box(*box).grown(0.044)))
                self.assertTrue(Box(*box).grown(0.05).holds(item.shape.box()))
                length = sum(math.dist(start, end) for start, end in item.shape.sides())
                self.assertAlmostEqual(length, length_mm, delta=0.01)

    def test_note_about_the_purpose_is_kept(self) -> None:
        file = read_gerber(
            "any.gbr", f"G04 #@! TF.FileFunction,Copper,L1,Top*\n{HEADER}M02*"
        )
        self.assertEqual((file.name, file.function), ("any.gbr", "Copper,L1,Top"))


class RefusalTest(unittest.TestCase):
    """Whatever could add or take away copper without the reader knowing it."""

    def test_unknown_content_stops_the_reader(self) -> None:
        pen = "%ADD10C,0.200000*%\nD10*\n"
        for name, body, message in (
            ("clear polarity", "%LPC*%\n", "unknown command '%LPC"),
            ("repeated block", "%SRX2Y1I5.0J0*%\n", "unknown command '%SR"),
            ("turned aperture", "%LR90*%\n", "unknown command '%LR"),
            ("scaled aperture", "%LS0.5*%\n", "unknown command '%LS"),
            ("inches", "%MOIN*%\n", "unknown command '%MOIN"),
            ("other format", "%FSLAX45Y45*%\n", "unknown command '%FSLAX45"),
            ("old exposure command", "G54D10*\n", "unknown command 'G54D10'"),
            ("only one coordinate", f"{pen}X5000000D03*\n", "unknown command 'X5"),
            ("aperture without a name", "D11*\n", "aperture D11 is not defined"),
            ("pad without an aperture", "X0Y0D03*\n", "no aperture is chosen"),
            ("line without a start", f"{pen}X0Y0D01*\n", "a line without a start"),
            (
                "arc without a centre",
                f"{pen}X0Y0D02*\nG02*\nX1000000Y0D01*\n",
                "an arc needs a centre",
            ),
            (
                "arc that misses its end",
                f"{pen}X0Y0D02*\nG02*\nX3000000Y0I1000000J0D01*\n",
                "different radii",
            ),
            (
                "square pen",
                "%ADD10R,0.200000X0.200000*%\nD10*\nX0Y0D02*\nX1000000Y0D01*\n",
                "not round",
            ),
            ("open contour", AREA.replace("X0Y0D01*\n", ""), "does not close"),
            ("second contour", AREA.replace("G37", "X5000000Y0D02*\nG37"), "second"),
            ("pad in an area", f"{pen}{AREA.replace('G37', 'X0Y0D03*G37')}", "inside"),
            ("area in an area", AREA.replace("G37", "G36*G37"), "unknown command 'G36"),
            ("unfinished area", AREA.replace("G37*\n", ""), "cut off"),
            ("text after the end", "M02*\nX0Y0D03*\n", "after the end"),
            ("hole in an aperture", "%ADD10C,0.6X0.3*%\n", "unknown aperture C with 2"),
            ("polygon", "%ADD10P,1.000000X6*%\n", "unknown aperture P"),
            (
                "macro that takes copper away",
                "%AMHole*\n1,0,0.5,0,0*%\n%ADD10Hole,0*%\n",
                "unknown macro in aperture Hole",
            ),
            (
                "turned outline",
                "%AMFree*\n4,1,3,0,0,1,0,0,1,0,0,$1*%\n%ADD10Free,90.0*%\n",
                "is turned",
            ),
            (
                "open outline",
                "%AMFree*\n4,1,3,0,0,1,0,0,1,1,1,$1*%\n%ADD10Free,0*%\n",
                "does not close",
            ),
            (
                "turned rounded rectangle",
                f"{ROUND_RECT}%ADD10RoundRect,0.100000X{CORNERS}X45*%\n",
                "unknown macro in aperture RoundRect",
            ),
        ):
            with (
                self.subTest(name),
                self.assertRaisesRegex(
                    ValueError, f"^F_Cu.gbr: .*{re.escape(message)}"
                ),
            ):
                drawn(body)

    def test_each_line_of_the_header_is_needed(self) -> None:
        pad = "%ADD10C,0.200000*%\nD10*\nX0Y0D03*\n"
        self.assertEqual(len(drawn(pad)), 1)
        for line in HEADER.splitlines()[:3]:
            with (
                self.subTest(line),
                self.assertRaisesRegex(ValueError, "millimetres with six decimals"),
            ):
                drawn(pad, HEADER.replace(line, ""))

    def test_file_that_was_cut_off_stops_the_reader(self) -> None:
        for content, message in (
            (HEADER, "cut off before its end"),
            (f"{HEADER}X0Y0", r"unfinished command '\\nX0Y0'"),
            ("", "cut off before its end"),
        ):
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                read_gerber("F_Cu.gbr", content)


if __name__ == "__main__":
    unittest.main()
