"""The committed track plan of the control strip keeps clear of everything around it."""

import unittest
from dataclasses import replace
from math import hypot
from pathlib import Path

from shared.dimensions import Rect, pi_header_pin_xy
from shared.dimensions.layout_bodies import CONTRACT, Layout
from shared.dimensions.track_plan import (
    Copper,
    distance_to_rect,
    read_track_plan,
    track_checks,
    track_violations,
)
from shared.electronics.references import ComponentReference
from shared.wiring import HEADER_NETS, HOST_GPIO

ROOT = Path(__file__).resolve().parents[3]
PLAN_FILE = ROOT / "docs/superpowers/specs/2026-12-24-final-hardware-strip-tracks.csv"
# Subject | distance | smallest distance allowed: the tightest place of each rule, worked
# out from the coordinates in the file and the data sheet.
_MEASURED = """
LED_DATA_R track at (101.41, -238) to R28 RES_33                    | 0.7   | 0.2
LCD_MOSI_R via at (61, -194.92) to R65 RES_330                      | 0.52  | 0.2
LED_DATA_R track at (-56, -238) to the board screw (-62, -196)      | 0.4   | 0.0
LCD_CS_N via at (62.8, -187.3) to the board screw (58.5, -169)      | 12.998 | 0.0
LCD_BL_PWM track at (98, -221.5) to the Pi spacer (94, -209)        | 1.01  | 0.2
LCD_BL_PWM track at (98, -178.8) to the Pi spacer (94, -183)        | 1.21  | 0.2
TOUCH_SCL track at (128.08, -232) to header pin 15                  | 0.32  | 0.2
LED_DATA_R track at (101.41, -238) to the board edge                | 1.9   | 0.5
LED_CLK_R track at (-55, -237.1) to the screen opening              | 3.9   | 0.5
LED_EN track at (102.68, -236) to the Pi opening                    | 0.9   | 0.5
I2C_SDA track at (144.59, -230.73) to the antenna area (151.5, -220.5) | 0.25 | 0.0
"""
_HEADER = "kind,net,layer,x0_mm,y0_mm,x1_mm,y1_mm,width_or_via_mm\n"

_TOP = (False,)
_BOTTOM = (True,)
_BOTH = (False, True)


def _track(
    start: tuple[float, float],
    end: tuple[float, float],
    sides: tuple[bool, ...] = _TOP,
    net: str = "LED_EN",
) -> tuple[Copper, ...]:
    return (Copper(net, start, end, 0.2, sides),)


def _moved(reference: ComponentReference, x_mm: float, y_mm: float) -> Layout:
    placed = replace(CONTRACT.placements[reference], centre_mm=(x_mm, y_mm))
    return replace(CONTRACT, placements={**CONTRACT.placements, reference: placed})


class CommittedPlanTest(unittest.TestCase):
    def setUp(self) -> None:
        self.plan = read_track_plan(PLAN_FILE.read_text(encoding="utf-8"))

    def test_the_plan_is_clear_of_parts_screws_openings_and_pins(self) -> None:
        self.assertEqual(track_violations(self.plan), ())

    def test_each_rule_measures_the_distance_and_asks_for_the_one_it_should(
        self,
    ) -> None:
        measured = {check.subject: check for check in track_checks(self.plan)}
        for line in _MEASURED.strip().splitlines():
            subject, distance, required = (cell.strip() for cell in line.split("|"))
            with self.subTest(subject=subject):
                check = measured[subject]
                self.assertAlmostEqual(check.distance_mm, float(distance), places=3)
                self.assertEqual(check.required_mm, float(required))

    def test_every_track_and_via_is_read(self) -> None:
        vias = [copper for copper in self.plan if len(copper.sides) == 2]
        self.assertEqual((len(self.plan), len(vias)), (160, 34))

    def test_every_pi_signal_is_planned_and_starts_at_its_header_pin(self) -> None:
        planned = {copper.net for copper in self.plan}
        self.assertLessEqual({signal.value for signal in HOST_GPIO}, planned)
        for signal in HOST_GPIO:
            pin = next(pin for pin, net in HEADER_NETS.items() if net == signal.value)
            x, y = pi_header_pin_xy(int(pin.value))
            nearest = min(
                hypot(end[0] - x, end[1] - y)
                for copper in self.plan
                if copper.net == signal.value
                for end in (copper.start, copper.end)
            )
            self.assertAlmostEqual(nearest, 0.0, msg=signal.value)

    def test_a_part_moved_onto_a_track_is_found(self) -> None:
        """The clock of the LEDs runs along y -237.1, far left of its resistor."""
        layout = _moved(ComponentReference.LED_SWITCH_INPUT, 20.0, -237.0)
        found = track_violations(self.plan, layout)
        self.assertTrue(any("C149 CAP_10U" in line for line in found), found)

    def test_a_board_screw_moved_onto_a_track_is_found(self) -> None:
        layout = replace(CONTRACT, board_screws=(*CONTRACT.board_screws, (0.0, -237.0)))
        found = track_violations(self.plan, layout)
        self.assertTrue(any("board screw (0, -237)" in line for line in found), found)


class TrackFaultTest(unittest.TestCase):
    def assert_caught(
        self,
        plan: tuple[Copper, ...],
        message: str,
        layout: Layout = CONTRACT,
    ) -> None:
        found = track_violations(plan, layout)
        self.assertTrue(
            any(message in line for line in found), f"{message!r} not in {found}"
        )

    def test_a_track_under_a_foreign_part(self) -> None:
        self.assert_caught(
            _track((-90.0, -220.0), (-60.0, -220.0)), "to Q3 INPUT_TRANSISTOR"
        )
        self.assert_caught(
            _track((-104.0, -190.0), (-104.0, -174.0), _BOTTOM), "to C140 CAP_470U"
        )

    def test_a_part_on_the_other_side_does_not_count(self) -> None:
        checked = {
            check.subject
            for check in track_checks(_track((-90.0, -220.0), (-60.0, -220.0), _BOTTOM))
        }
        self.assertFalse(any("Q3" in subject for subject in checked))

    def test_a_via_counts_on_both_sides(self) -> None:
        for point, part in (((-75.0, -220.0), "Q3"), ((-104.0, -182.0), "C140")):
            with self.subTest(part=part):
                self.assert_caught(_track(point, point, _BOTH), f"to {part}")

    def test_a_track_through_a_foreign_header_pin(self) -> None:
        self.assert_caught(
            _track((147.13, -229.0), (147.13, -231.0), _BOTTOM), "to header pin 1"
        )

    def test_a_track_beside_a_spacer_screw_or_the_spacer(self) -> None:
        for sides in (_TOP, _BOTTOM):
            with self.subTest(sides=sides):
                self.assert_caught(
                    _track((94.0, -215.0), (94.0, -205.0), sides),
                    "to the Pi spacer (94, -209)",
                )

    def test_a_track_beside_an_opening(self) -> None:
        self.assert_caught(
            _track((-40.0, -229.5), (40.0, -229.5)), "to the screen opening"
        )
        self.assert_caught(_track((91.2, -230.0), (91.2, -190.0)), "to the Pi opening")

    def test_a_track_at_each_board_edge(self) -> None:
        for start, end in (
            ((-159.6, 0.0), (-159.6, 10.0)),
            ((159.6, 0.0), (159.6, 10.0)),
            ((0.0, -239.6), (10.0, -239.6)),
            ((0.0, 159.6), (10.0, 159.6)),
        ):
            with self.subTest(start=start):
                self.assert_caught(_track(start, end), "to the board edge")

    def test_the_worst_fault_comes_first(self) -> None:
        close = _track((-159.6, 0.0), (-159.6, 10.0))
        closer = _track((-159.8, 20.0), (-159.8, 30.0))
        found = track_violations(close + closer)
        self.assertEqual(len(found), 2)
        self.assertIn("(-159.8, 20)", found[0])

    def test_a_track_under_the_antenna(self) -> None:
        self.assert_caught(
            _track((142.0, -220.0), (150.0, -220.0)), "to the antenna area"
        )

    def test_only_its_own_nets_may_reach_a_resistor(self) -> None:
        start, end = (98.87, -233.27), (98.87, -235.6)
        own = track_violations(_track(start, end, net="LED_CLK"))
        self.assertFalse(any("R28" in line for line in own), own)
        self.assert_caught(_track(start, end, net="LED_DATA"), "to R28 RES_33")

    def test_the_two_console_tracks_cannot_change_places(self) -> None:
        pad = (72.54, -167.0)
        own = track_violations(_track(pad, pad, _BOTTOM, net="UART_TX"))
        self.assertEqual(own, ())
        self.assert_caught(
            _track(pad, pad, _BOTTOM, net="UART_RX"), "to UART pad 2 below"
        )

    def test_the_receive_pad_belongs_to_the_far_side_of_its_resistor(self) -> None:
        pad = (75.08, -167.0)
        own = track_violations(_track(pad, pad, _BOTH, net="UART_RX_R"))
        self.assertEqual(own, ())
        self.assert_caught(
            _track(pad, pad, _BOTTOM, net="UART_RX"), "to UART pad 3 below"
        )


class PlanFileTest(unittest.TestCase):
    def test_each_side_of_a_series_resistor_is_a_net_of_its_own(self) -> None:
        rows = "".join(
            f"track,{net},F.Cu,0,0,1,0,0.2\n"
            for net in (
                "LED_CLK (Pi side)",
                "LED_CLK (buffer side)",
                "UART_RX (pad side)",
                "LCD_SCLK (Pi side)",
                "LCD_SCLK (between its resistors)",
                "LCD_SCLK (cable side)",
                "LED_EN",
            )
        )
        self.assertEqual(
            [copper.net for copper in read_track_plan(_HEADER + rows)],
            [
                *("LED_CLK", "LED_CLK_R", "UART_RX_R"),
                *("LCD_SCLK", "LCD_SCLK_R", "LCD_SCLK_CABLE", "LED_EN"),
            ],
        )

    def test_rows_that_make_no_sense_are_refused(self) -> None:
        for row in (
            "track,LED_CLK,F.Cu,0,0,1,0,0.2",
            "track,LED_CLK (far side),F.Cu,0,0,1,0,0.2",
            "track,LED_CLK (cable side),F.Cu,0,0,1,0,0.2",
            "track,LCD_SCLK (buffer side),F.Cu,0,0,1,0,0.2",
            "track,LED_EN (Pi side),F.Cu,0,0,1,0,0.2",
            "track,NO_SUCH_NET,F.Cu,0,0,1,0,0.2",
            "track,LED_EN,In1.Cu,0,0,1,0,0.2",
            "track,LED_EN,F.Cu-B.Cu,0,0,1,0,0.2",
            "via,LED_EN,F.Cu,0,0,,,0.6",
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                read_track_plan(_HEADER + row + "\n")


class SegmentDistanceTest(unittest.TestCase):
    """Distances from a straight track to a rectangle."""

    def test_known_distances(self) -> None:
        rect = Rect(0.0, 10.0, 0.0, 4.0)
        for start, end, expected in (
            ((2.0, -1.0), (2.0, 5.0), 0.0),
            ((-1.0, -1.0), (11.0, 5.0), 0.0),
            ((3.0, 2.0), (4.0, 2.0), 0.0),
            ((-3.0, 1.0), (-3.0, 2.0), 3.0),
            ((2.0, 6.0), (8.0, 6.0), 2.0),
            ((-5.0, 6.0), (15.0, 6.0), 2.0),
            ((13.0, 8.0), (20.0, 8.0), 5.0),
            # Past a corner, at 45 degrees: the corner itself is nearest.
            ((10.0, 6.0), (12.0, 4.0), 2.0**0.5),
        ):
            with self.subTest(start=start, end=end):
                self.assertAlmostEqual(distance_to_rect(start, end, rect), expected)


if __name__ == "__main__":
    unittest.main()
