"""The collision model: the final layout is clean and each known mistake is caught.

Each fault below is a mistake that was made or considered during the design. A model that
misses one of them has a hole, so every test names the message it expects.
"""

import re
import unittest
from dataclasses import replace
from itertools import combinations
from pathlib import Path
from unittest.mock import patch

from shared.components import touchscreen
from shared.components.touchscreen import ModuleBox
from shared.dimensions import (
    PI_3A_PLUS,
    PI_3B,
    PI_4B,
    PI_5,
    PI_MODELS,
    PI_ZERO_2W,
    Rect,
    layout_bodies,
)
from shared.dimensions.layout_bodies import (
    CONTRACT,
    Body,
    BodyKind,
    Layout,
    fixed_bodies,
    pi_bodies,
)
from shared.dimensions.layout_model import checks, violations
from shared.dimensions.raspberry_pi import PI_TOP_FACE_Z_MM, PiBox, PiModel
from shared.dimensions.shapes import Point, outline
from shared.electronics.references import ComponentReference

# Subject | distance | smallest distance allowed. One line for each rule of the model, and
# the tightest place where it has several. The distances are worked out from the data
# sheet, so a rule that measures something else, or asks for less, fails here.
_MEASURED = """
UART pad 1 on top to UART pad 2 on top                                 | 0.74   | 0.5
LED H1 to board screw (-120, -120)                                     | 0.953  | 0.5
Hall sensor H8 to Hall bypass H8                                       | 0.405  | 0.4
spacer screw (94, -183) to spacer screw (94, -232) | 44.0 | 0.5
spacer (94, -232) to J1 PI_SOCKET                                      | 0.46   | 0.4
USB-C plug to D1 TVS_20V                                               | 10.825 | 0.5
rocker to C140 CAP_470U                                                | 48.15  | 0.5
rocker lead to C140 CAP_470U                                           | 16.25  | 0.5
screen circuit board to board screw (-40, -120)                        | 47.05  | 1.0
Raspberry Pi 3 Model B edge connectors to boss (110, -170)             | 3.2    | 1.0
Raspberry Pi 3 Model B USB and Ethernet sockets to UART pad 1 on top   | 13.2   | 0.9
screen post (-46.000, -175.250) to ribbon slack                        | 2.95   | 1.0
screen post base (-46.000, -175.250) to ribbon slack                   | 1.65   | 1.0
ribbon plug at J5 to screen post base (46.000, -224.750)               | 1.67   | 1.0
R28 RES_33 to the board edge                                           | 2.8    | 2.5
J5 DISPLAY_CONNECTOR to the screen opening                             | 1.05   | 1.0
Q11 TOUCH_BUS_MOSFET to J5 DISPLAY_CONNECTOR tails                     | 0.73   | 0.5
J1 PI_SOCKET to the Pi opening                                         | 6.35   | 1.0
J1 PI_SOCKET to the antenna area (151.5, -220.5)                       | 0.45   | 0.0
board screw (58.5, -169) to the screen opening                         | 2.366  | 0.4
spacer screw (94, -183) to the Pi opening                              | 0.5    | 0.4
Raspberry Pi 3 Model B USB and Ethernet sockets inside its board opening | 1.1  | 1.0
screen pin header inside its board opening                             | 2.73   | 1.0
screen post (46.000, -224.750) inside its board opening                | 1.0    | 1.0
screw hole (58.5, -169) to an opening                                  | 5.466  | 2.0
spacer hole (94, -232) to an opening                                   | 1.65   | 1.5
board between the openings                                             | 15.0   | 8.0
board in front of the screen                                           | 10.0   | 8.0
board in front of the Pi                                               | 5.0    | 4.0
+5V path above the screen opening                                      | 20.825 | 20.0
+5V path past the screw (110, -170)                                    | 21.025 | 20.0
+5V path beside the screw (110, -170)                                  | 25.2   | 20.0
signals between the Pi opening and UART pad 1 on top                   | 11.1   | 6.0
J1 PI_SOCKET to the case ledge                                         | 2.95   | 0.7
C1 CAP_470U above the floor                                            | 5.45   | 0.8
Raspberry Pi 3 Model B board and underside to the case ledge           | 2.0    | 1.0
Raspberry Pi 3 Model B board and underside above the floor             | 4.01   | 0.8
ribbon slack to the case ledge                                         | 19.7   | 1.0
ribbon slack above the floor                                           | 0.8    | 0.8
rocker lead above the floor                                            | 1.5    | 0.8
screen hole (46, -224.75) to the screw in its post                     | 0.1    | 0.1
screen screw (46, -224.75) to the panel                                | 0.69   | 0.5
screen screw (46, -224.75) under the plate                             | 0.85   | 0.15
screen header joints under the plate                                   | 0.32   | 0.15
screen touch cable under the plate                                     | 0.3    | 0.15
screen panel cable under the plate                                     | 0.23   | 0.15
screen backlight cable under the plate                                 | 0.23   | 0.15
ribbon plug at J5, one pin too far to the rear, onto a post            | 0.87   | 0.4
ribbon plug at the screen, one pin too far to the front, onto a post   | 0.87   | 0.4
board screw (-120, -120) under the plate                               | 0.2    | 0.15
screen glass inside the plate opening                                  | 0.6    | 0.55
D1 TVS_20V under the plate                                             | 1.55   | 0.15
Raspberry Pi 3 Model B USB and Ethernet sockets under the plate        | 1.59   | 1.0
USB-C plug beside its opening                                          | 1.5    | 1.0
USB-C plug above and below its opening                                 | 1.13   | 1.0
case above the USB-C opening                                           | 2.55   | 1.5
ledge above the rocker pocket                                          | 2.5    | 2.0
front wall from the side wall to the rocker pocket                     | 35.25  | 0.0
front wall from the rocker pocket to the USB-C opening                 | 15.25  | 2.0
front wall from the USB-C opening to an air outlet                     | 115.5  | 2.0
front wall from an air outlet to the side wall                         | 0.5    | 0.0
ledge above the air outlets                                            | 3.45   | 2.0
plate screw (0, -244.4): insert to the board pocket                    | 1.7    | 1.6
plate screw (0, -244.4): recess to the plate edge                      | 1.5    | 1.5
plate screw (0, -244.4): recess to the screen opening                  | 12.15  | 2.0
plate screw (-164.4, -244.4): insert to the rocker pocket              | 40.15  | 2.0
plate screw (0, -244.4): insert to the USB-C opening                   | 65.5   | 2.0
plate screw (164.4, -244.4): insert to the air outlet at x 150         | 5.4    | 2.0
rim beside the plate                                                   | 2.3    | 2.0
finger notch at x -40 to the board pocket                              | 7.3    | 2.0
finger notch at x -40 under the plate                                  | 1.8    | 1.0
finger notch at x -40 to the plate screw (0, -244.4)                   | 30.699 | 1.6
finger notch at x 40 to the opening at x 48                            | 7.0    | 2.0
foot (-161, -244) to the case edge                                     | 3.41   | 2.0
foot (161, -244) to the hatch cover                                    | 1.41   | 1.0
foot (161, -244) to the vent at -230                                   | 23.063 | 1.5
vent at -230 to the hatch cover                                        | 2.0    | 2.0
vent at -190 to the boss (110, -170)                                   | 13.4   | 0.0
hatch screw (165.2, -234) to the hatch                                 | 2.5    | 1.6
hatch screw (165.2, -234) to the outside                               | 5.8    | 2.0
hatch screw (165.2, -234) to the cavity                                | 5.7    | 1.6
hatch screw (165.2, -234) inside the cover                             | 1.0    | 1.0
hatch cover over its opening                                           | 1.0    | 1.0
hatch cover to the outside                                             | 1.0    | 1.0
side wall beside the card pocket                                       | 2.0    | 2.0
ledge cut meets the cavity and the board pocket                        | 0.0    | 0.0
card above and below in its pocket                                     | 4.21   | 1.0
card clear of the Pi in its pocket                                     | 0.5    | 0.5
card beside its pocket                                                 | 1.5    | 1.0
card tip to the end of the ledge cut                                   | 2.2    | 1.0
card beside the ledge cut                                              | 2.0    | 1.0
"""


# The limits of the bench check `screen`, in the order of its sentence.
_BENCH_LIMITS = re.compile(
    r"solder joints stand at most (\S+) mm above the circuit board, the cable of the touch "
    r"panel at most (\S+) mm and those of the display at most (\S+) mm\. Past the glass the "
    r"cable of the touch panel stands out at most (\S+) mm, those of the display at most "
    r"(\S+) mm\."
)
# The same limits in the request to the shop that buys the first screen.
_REQUEST_LIMITS = re.compile(
    r"solder joints at most (\S+) mm, cable of the touch panel at most (\S+) mm, cables of the "
    r"display at most (\S+) mm\. Past the edge of the glass: cable of the touch panel at most "
    r"(\S+) mm, cables of the display at most (\S+) mm\."
)
_DOCS = Path(__file__).resolve().parents[3] / "docs"


def _screen_limits(page: str, sentence: re.Pattern[str]) -> tuple[float, ...]:
    """The limits (mm) that a page of the documents gives for the end with the pins."""
    # A quotation has a mark at the start of every line.
    words = (_DOCS / page).read_text("utf-8").replace("\n>", "\n").split()
    limits = sentence.search(" ".join(words))
    assert limits is not None, page
    return tuple(map(float, limits.groups()))


def _moved(
    reference: ComponentReference, x_mm: float, y_mm: float, layout: Layout = CONTRACT
) -> Layout:
    """The layout with one strip part at another place."""
    placed = replace(layout.placements[reference], centre_mm=(x_mm, y_mm))
    return replace(layout, placements={**layout.placements, reference: placed})


def _screw_moved(old: Point, new: Point) -> Layout:
    screws = tuple(new if point == old else point for point in CONTRACT.board_screws)
    return replace(CONTRACT, board_screws=screws)


class LayoutTestCase(unittest.TestCase):
    def assert_caught(
        self, layout: Layout, message: str, pi: PiModel = PI_3B
    ) -> tuple[str, ...]:
        """The fault is reported, and in the words that name it."""
        found = violations(pi, layout)
        self.assertTrue(
            any(message in line for line in found), f"{message!r} not in {found}"
        )
        return found


class ContractLayoutTest(unittest.TestCase):
    def test_no_part_collides_with_any_pi_model(self) -> None:
        for model in PI_MODELS:
            with self.subTest(model=model.name):
                self.assertEqual(violations(model), ())

    def test_each_rule_measures_the_distance_and_asks_for_the_one_it_should(
        self,
    ) -> None:
        measured = {check.subject: check for check in checks(PI_3B)}
        for line in _MEASURED.strip().splitlines():
            subject, distance, required = (cell.strip() for cell in line.split("|"))
            with self.subTest(subject=subject):
                check = measured[subject]
                self.assertAlmostEqual(check.distance_mm, float(distance), places=3)
                self.assertAlmostEqual(check.required_mm, float(required))

    def test_the_model_holds_every_part_that_the_contract_places(self) -> None:
        """A part that is missing here could never be reported."""
        names = [body.name for body in fixed_bodies(CONTRACT)]
        for reference, placement in CONTRACT.placements.items():
            if placement.part is not None:
                self.assertIn(f"{reference.value} {placement.part.key}", names)
        for prefix, count in {
            "Hall sensor": 64,
            "Hall bypass": 64,
            "LED ": 64,
            "expander": 8,
            "boss": 20,
            "board screw": 20,
            "screen post (": 4,
            "screen post base": 4,
            "screen screw": 4,
            "UART pad": 6,
            "alignment mark": 6,
            "test pad": 12,
            "ribbon plug": 2,
            "ribbon slack": 1,
            "rocker": 2,
            "USB-C plug": 1,
        }.items():
            with self.subTest(prefix=prefix):
                self.assertEqual(sum(name.startswith(prefix) for name in names), count)

    def test_every_pi_brings_its_board_card_and_spacers(self) -> None:
        for model in PI_MODELS:
            with self.subTest(model=model.name):
                kinds = [body.kind for body in pi_bodies(model)]
                self.assertEqual(kinds.count(BodyKind.CARD), 1)
                self.assertEqual(kinds.count(BodyKind.SPACER), 4)
                self.assertEqual(kinds.count(BodyKind.SCREW_HEAD), 4)
                self.assertGreater(kinds.count(BodyKind.PI), 1)

    def test_body_names_are_unique(self) -> None:
        for model in PI_MODELS:
            bodies: tuple[Body, ...] = (*fixed_bodies(CONTRACT), *pi_bodies(model))
            names = [body.name for body in bodies]
            self.assertEqual(len(names), len(set(names)), model.name)

    def test_a_screen_at_the_limits_of_its_bench_check_fits(self) -> None:
        """Nobody prints a plate that presses on a screen which passed the check."""
        joints, touch, display, touch_out, display_out = _screen_limits(
            "bring-up.md", _BENCH_LIMITS
        )
        front = touchscreen.TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM

        def largest(box: ModuleBox, height: float, past_glass: float) -> ModuleBox:
            passed = replace(
                box,
                x_mm=(box.x_mm[1] - past_glass, box.x_mm[1]),
                z_mm=(front - height, front),
            )
            # The part of the contract passes the check too.
            self.assertGreaterEqual(box.x_mm[0], passed.x_mm[0] - 1e-9, box.name)
            self.assertGreaterEqual(box.z_mm[0], passed.z_mm[0] - 1e-9, box.name)
            return passed

        solder = touchscreen.TOUCHSCREEN_HEADER_JOINTS
        with patch.multiple(
            layout_bodies,
            TOUCHSCREEN_HEADER_JOINTS=largest(
                solder, joints, solder.x_mm[1] - solder.x_mm[0]
            ),
            TOUCHSCREEN_TOUCH_FLEX=largest(
                touchscreen.TOUCHSCREEN_TOUCH_FLEX, touch, touch_out
            ),
            TOUCHSCREEN_PANEL_CABLES=tuple(
                largest(cable, display, display_out)
                for cable in touchscreen.TOUCHSCREEN_PANEL_CABLES
            ),
        ):
            self.assertEqual(violations(PI_4B), ())

    def test_the_shop_measures_the_first_screen_against_the_same_limits(self) -> None:
        self.assertEqual(
            _screen_limits("fabrication.md", _REQUEST_LIMITS),
            _screen_limits("bring-up.md", _BENCH_LIMITS),
        )

    def test_the_skipped_pairs_are_far_apart(self) -> None:
        """The model leaves out pairs by their distance along X, never by mistake."""
        measured = {check.subject for check in checks(PI_3B)}
        bodies = (*fixed_bodies(CONTRACT), *pi_bodies(PI_3B))
        for a, b in combinations(bodies, 2):
            overlap = min(a.z_mm[1], b.z_mm[1]) - max(a.z_mm[0], b.z_mm[0])
            if overlap <= 0.0 or a.joints & b.joints:
                continue
            if {f"{a.name} to {b.name}", f"{b.name} to {a.name}"} & measured:
                continue
            along_x = max(a.outline.x0, b.outline.x0) - min(a.outline.x1, b.outline.x1)
            self.assertGreaterEqual(along_x, 1.0, f"{a.name} and {b.name}")

    def test_the_worst_fault_comes_first(self) -> None:
        # The board is measured after the bodies, but its opening is the worst place.
        found = violations(PI_3B, _screw_moved((110.0, -170.0), (0.0, -200.0)))
        missing = [
            float(line.split(", needs ")[1].split()[0])
            - float(line.rsplit(": ", 1)[1].split()[0])
            for line in found
        ]
        self.assertGreater(len(missing), 1)
        self.assertEqual(missing, sorted(missing, reverse=True))


class BoardFaultTest(LayoutTestCase):
    """Parts, holes and openings of the circuit board."""

    def test_a_boss_in_the_pi(self) -> None:
        self.assert_caught(
            _screw_moved((110.0, -170.0), (144.0, -200.0)), "boss (144, -200) to"
        )

    def test_a_boss_in_the_screen_opening(self) -> None:
        self.assert_caught(
            _screw_moved((58.5, -169.0), (43.0, -200.0)),
            "screw hole (43, -200) to an opening",
        )

    def test_a_boss_under_the_ribbon(self) -> None:
        self.assert_caught(
            _screw_moved((58.5, -169.0), (41.0, -200.0)),
            "ribbon slack to boss (41, -200)",
        )

    def test_a_boss_at_the_edge_of_the_screen_opening(self) -> None:
        self.assert_caught(
            _screw_moved((-62.0, -196.0), (-55.0, -200.0)),
            "board screw (-55, -200) to the screen opening",
        )

    def test_a_boss_in_the_five_volt_path(self) -> None:
        self.assert_caught(
            _screw_moved((110.0, -170.0), (110.0, -162.0)),
            "+5V path past the screw (110, -162)",
        )
        self.assert_caught(
            _screw_moved((110.0, -170.0), (125.0, -170.0)),
            "+5V path beside the screw (125, -170)",
        )

    def test_a_screen_opening_that_narrows_the_five_volt_path(self) -> None:
        opening = replace(CONTRACT.screen_opening, y1=-163.0)
        self.assert_caught(
            replace(CONTRACT, screen_opening=opening),
            "+5V path above the screen opening",
        )

    def test_a_way_too_narrow_for_the_display_lines(self) -> None:
        """They pass above the Pi opening, below the pads of the serial console."""
        opening = replace(CONTRACT.pi_opening, y1=-174.0)
        self.assert_caught(
            replace(CONTRACT, pi_opening=opening),
            "signals between the Pi opening and UART pad",
        )
        self.assert_caught(
            _moved(ComponentReference.LED_LEVEL_SHIFTER_BYPASS, 80.0, -175.0),
            "signals between the Pi opening and C7 CAP_100N",
        )

    def test_a_washer_on_an_led(self) -> None:
        self.assert_caught(replace(CONTRACT, washer_reach_mm=6.0), "LED ")

    def test_the_bulk_capacitor_over_the_rocker_lead(self) -> None:
        self.assert_caught(
            _moved(ComponentReference.FIVE_VOLT_BULK, -104.0, -212.0),
            "C1 CAP_470U",
        )

    def test_the_display_connector_over_the_pi_opening(self) -> None:
        self.assert_caught(
            _moved(ComponentReference.DISPLAY_CONNECTOR, 63.5, -200.0),
            "J5 DISPLAY_CONNECTOR to the Pi opening",
        )

    def test_two_parts_too_close_together(self) -> None:
        self.assert_caught(
            _moved(ComponentReference.LED_LEVEL_SHIFTER_BYPASS, -123.4, -172.0),
            "U5 AHCT125 to C7 CAP_100N",
        )

    def test_a_part_at_the_board_edge(self) -> None:
        self.assert_caught(
            _moved(ComponentReference.LED_CLOCK_HOST_SERIES, 98.87, -238.0),
            "R28 RES_33 to the board edge",
        )

    def test_a_part_under_the_pi_antenna(self) -> None:
        self.assert_caught(
            _moved(ComponentReference.LED_LEVEL_SHIFTER_BYPASS, 150.0, -220.0),
            "C7 CAP_100N to the antenna area",
        )

    def test_a_part_on_the_case_ledge(self) -> None:
        self.assert_caught(
            _moved(ComponentReference.LED_BULK, -153.0, -182.0),
            "C140 CAP_470U to the case ledge",
        )

    def test_a_part_that_the_ledge_reaches_when_the_board_shifts(self) -> None:
        """The board can lie 0.7 mm off centre in its pocket; here 0.5 mm are left."""
        self.assert_caught(
            _moved(ComponentReference.LED_BULK, -152.75, -182.0),
            "C140 CAP_470U to the case ledge: 0.50 mm, needs 0.7 mm",
        )

    def test_openings_that_leave_a_weak_board(self) -> None:
        screen, pi = CONTRACT.screen_opening, CONTRACT.pi_opening
        self.assert_caught(
            replace(CONTRACT, pi_opening=replace(pi, x0=48.0)),
            "board between the openings",
        )
        self.assert_caught(
            replace(CONTRACT, pi_opening=replace(pi, y0=-237.0)),
            "board in front of the Pi",
        )
        self.assert_caught(
            replace(CONTRACT, screen_opening=replace(screen, y0=-233.0)),
            "board in front of the screen",
        )

    def test_a_tall_socket_at_the_edge_of_the_pi_opening(self) -> None:
        opening = replace(CONTRACT.pi_opening, y1=-184.0)
        self.assert_caught(
            replace(CONTRACT, pi_opening=opening), "inside its board opening"
        )

    def test_a_capacitor_that_reaches_the_floor(self) -> None:
        placed = CONTRACT.placements[ComponentReference.FIVE_VOLT_BULK]
        assert placed.part is not None
        tall = replace(placed, part=replace(placed.part, envelope_mm=(8.5, 8.5, 18.0)))
        self.assert_caught(
            replace(
                CONTRACT,
                placements={
                    **CONTRACT.placements,
                    ComponentReference.FIVE_VOLT_BULK: tall,
                },
            ),
            "C1 CAP_470U above the floor",
        )


class PlateFaultTest(LayoutTestCase):
    """The plate over the strip and its screws."""

    def test_no_relief_over_the_pi(self) -> None:
        found = self.assert_caught(
            replace(CONTRACT, plate_relief_depth_mm=0.0), "under the plate"
        )
        self.assertTrue(any("Raspberry Pi 3 Model B" in line for line in found))

    def test_a_relief_too_small_for_the_tall_sockets(self) -> None:
        # The sockets of the 3B end at y -181.1. They count as covered only when the relief
        # goes on for more than half a millimetre.
        for y1 in (-195.0, -180.7):
            with self.subTest(y1=y1):
                relief = replace(CONTRACT.plate_relief, y1=y1)
                self.assert_caught(
                    replace(CONTRACT, plate_relief=relief), "under the plate"
                )

    def test_a_plate_opening_that_pinches_the_glass(self) -> None:
        opening = CONTRACT.plate_screen_opening.grown(-0.3)
        self.assert_caught(
            replace(CONTRACT, plate_screen_opening=opening), "inside the plate opening"
        )

    def test_a_plate_that_presses_on_the_ends_of_the_screen(self) -> None:
        """Each pocket is there for a part: without it that part carries the plate."""
        pockets = CONTRACT.plate_pockets
        pin_end, touch = len(pockets) - 2, len(pockets) - 1
        for index, message in (
            (0, "screen screw (-46, -224.75) under the plate"),
            (pin_end, "screen header joints under the plate"),
            (pin_end, "screen panel cable under the plate"),
            (pin_end, "screen backlight cable under the plate"),
            (touch, "screen touch cable under the plate"),
        ):
            with self.subTest(message):
                fewer = tuple(p for i, p in enumerate(pockets) if i != index)
                self.assert_caught(replace(CONTRACT, plate_pockets=fewer), message)

    def test_a_rib_beside_the_glass_presses_on_the_cable_of_the_panel(self) -> None:
        """The plate opening alone leaves 0.6 mm, and the cable stands out 0.8 mm."""
        *heads, (pin_end, depth), touch = CONTRACT.plate_pockets
        for name, rib in (("panel cable", 1.7), ("backlight cable", 0.1)):
            closed = replace(
                outline(pin_end), x1=CONTRACT.plate_screen_opening.x0 - rib
            )
            with self.subTest(name):
                self.assert_caught(
                    replace(CONTRACT, plate_pockets=(*heads, (closed, depth), touch)),
                    f"screen {name} under the plate: -1.17 mm",
                )

    def test_a_screw_head_that_touches_the_plate(self) -> None:
        self.assert_caught(
            replace(CONTRACT, screw_head_height_mm=4.0),
            "board screw (-120, -120) under the plate",
        )

    def test_plate_screws_too_close_to_the_board_pocket(self) -> None:
        screws = tuple(
            (
                x - 0.2 if x > 0 else x + 0.2 if x < 0 else x,
                164.2 if y > 100 else -244.2 if y < -200 else y,
            )
            for x, y in CONTRACT.plate_screws
        )
        self.assert_caught(
            replace(CONTRACT, plate_screws=screws), "insert to the board pocket"
        )

    def test_plate_screws_too_close_to_the_plate_edge(self) -> None:
        screws = tuple((x * 1.004, y) for x, y in CONTRACT.plate_screws)
        self.assert_caught(
            replace(CONTRACT, plate_screws=screws), "recess to the plate edge"
        )

    def test_a_plate_screw_over_an_air_outlet(self) -> None:
        screws = (*CONTRACT.plate_screws, (57.0, -244.4))
        self.assert_caught(
            replace(CONTRACT, plate_screws=screws), "insert to the air outlet at x 48"
        )

    def test_a_plate_screw_beside_the_screen(self) -> None:
        screws = (*CONTRACT.plate_screws, (0.0, -234.0))
        self.assert_caught(
            replace(CONTRACT, plate_screws=screws), "recess to the screen opening"
        )


class CaseFaultTest(LayoutTestCase):
    """Walls, floor and the way of the microSD card."""

    def test_a_frame_of_twelve_millimetres(self) -> None:
        self.assert_caught(
            replace(CONTRACT, case=CONTRACT.case.grown(-1.0)), "rim beside the plate"
        )

    def test_the_usb_opening_beside_the_plug(self) -> None:
        self.assert_caught(
            replace(CONTRACT, usb_opening_x_mm=(-80.5, -65.5)),
            "USB-C plug beside its opening",
        )
        self.assert_caught(
            replace(CONTRACT, usb_opening_z_mm=(16.0, 26.0)),
            "case above the USB-C opening",
        )
        self.assert_caught(
            replace(CONTRACT, usb_opening_z_mm=(17.0, 24.45)),
            "USB-C plug above and below its opening",
        )

    def test_the_rocker_pocket_beside_the_usb_opening(self) -> None:
        self.assert_caught(
            replace(CONTRACT, rocker_x_mm=-95.0),
            "front wall from the rocker pocket to the USB-C opening",
        )

    def test_the_rocker_pocket_through_the_ledge(self) -> None:
        self.assert_caught(
            replace(CONTRACT, rocker_pocket_z_mm=(3.0, 20.0)),
            "ledge above the rocker pocket",
        )

    def test_air_outlets_through_the_ledge(self) -> None:
        self.assert_caught(
            replace(CONTRACT, outlet_slot_z_mm=(8.0, 20.0)),
            "ledge above the air outlets",
        )

    def test_a_finger_notch_over_an_air_outlet(self) -> None:
        self.assert_caught(
            replace(CONTRACT, finger_notches=(Rect(32.5, 47.5, -247.0, -242.0),)),
            "finger notch at x 40 to the board pocket",
        )
        self.assert_caught(
            replace(CONTRACT, finger_notches=(Rect(-82.0, -68.0, -253.0, -248.0),)),
            "finger notch at x -75 to the opening at x -82.5",
        )

    def test_a_finger_notch_that_misses_the_plate_or_meets_its_screw(self) -> None:
        self.assert_caught(
            replace(CONTRACT, finger_notches=(Rect(32.5, 47.5, -253.0, -249.5),)),
            "finger notch at x 40 under the plate",
        )
        self.assert_caught(
            replace(CONTRACT, finger_notches=(Rect(-7.5, 7.5, -253.0, -247.0),)),
            "finger notch at x 0 to the plate screw (0, -244.4)",
        )

    def test_a_foot_on_a_vent_or_the_hatch(self) -> None:
        for foot, message in (
            ((116.0, -210.0), "to the vent at"),
            ((145.0, -215.0), "to the hatch cover"),
            ((170.0, 100.0), "to the case edge"),
        ):
            with self.subTest(foot=foot):
                self.assert_caught(
                    replace(CONTRACT, feet=(*CONTRACT.feet, foot)), message
                )

    def test_a_vent_under_the_hatch_cover_or_a_boss(self) -> None:
        wide = tuple(replace(vent, x1=137.0) for vent in CONTRACT.vents)
        self.assert_caught(replace(CONTRACT, vents=wide), "to the hatch cover")
        rear = (*CONTRACT.vents, Rect(96.0, 136.0, -171.5, -168.5))
        self.assert_caught(replace(CONTRACT, vents=rear), "to the boss (110, -170)")

    def test_a_screen_post_away_from_its_hole(self) -> None:
        posts = tuple((x + 0.2, y) for x, y in CONTRACT.screen_posts)
        self.assert_caught(
            replace(CONTRACT, screen_posts=posts), "to the screw in its post"
        )

    def test_posts_that_let_a_plug_sit_one_pin_off(self) -> None:
        """Only a post beside each end of the plugs keeps 5 V from the ground pin."""
        for side, sign in (("rear", 1), ("front", -1)):
            posts = tuple(
                (x, y + sign * 3.0 if (y > -200.0) == (sign > 0) else y)
                for x, y in CONTRACT.screen_posts
            )
            found = self.assert_caught(
                replace(CONTRACT, screen_posts=posts), f"one pin too far to the {side}"
            )
            self.assertEqual(sum("onto a post" in line for line in found), 2)

    def test_a_ribbon_that_reaches_the_pi(self) -> None:
        cable = replace(CONTRACT.cable_reserve, x1=80.0)
        self.assert_caught(replace(CONTRACT, cable_reserve=cable), "ribbon slack")

    def test_a_card_without_room_to_leave(self) -> None:
        self.assert_caught(
            replace(CONTRACT, card_pocket_z_mm=(3.0, 9.0)),
            "card above and below in its pocket",
        )
        shallow_pocket = replace(CONTRACT.hatch_opening, x1=170.5)
        self.assert_caught(
            replace(CONTRACT, hatch_opening=shallow_pocket),
            "card clear of the Pi in its pocket",
        )
        short_cut = replace(CONTRACT.card_ledge_cut, y0=-212.0)
        self.assert_caught(
            replace(CONTRACT, card_ledge_cut=short_cut), "card beside the ledge cut"
        )

        shallow_cut = replace(CONTRACT.card_ledge_cut, x0=159.0)
        self.assert_caught(
            replace(CONTRACT, card_ledge_cut=shallow_cut),
            "ledge cut meets the cavity and the board pocket",
        )

    def test_a_hatch_screw_without_plastic_around_it(self) -> None:
        for screw, message in (
            ((165.2, -231.0), "to the hatch"),
            ((169.5, -234.0), "to the outside"),
            ((160.0, -234.0), "to the cavity"),
            ((165.2, -236.0), "inside the cover"),
        ):
            with self.subTest(screw=screw):
                self.assert_caught(
                    replace(CONTRACT, hatch_screws=(screw, (165.2, -196.0))),
                    f"hatch screw ({screw[0]:g}, {screw[1]:g}) {message}",
                )

    def test_a_thin_side_wall_beside_the_card_pocket(self) -> None:
        opening = replace(CONTRACT.hatch_opening, x1=171.5)
        self.assert_caught(
            replace(CONTRACT, hatch_opening=opening),
            "side wall beside the card pocket",
        )


class PiModelTest(LayoutTestCase):
    """Each Pi model is measured with its own parts, not with those of the 3B."""

    def test_a_fault_that_only_one_model_shows(self) -> None:
        """A capacitor beside the Pi Zero 2 W lies under the board of the 3B."""
        layout = _moved(ComponentReference.FIVE_VOLT_BULK, 122.0, -190.0)
        self.assert_caught(layout, "C1 CAP_470U", PI_3B)
        self.assertFalse(
            any(
                "Raspberry Pi Zero 2 W" in line
                for line in violations(PI_ZERO_2W, layout)
            )
        )

    def test_a_part_that_is_too_tall_on_any_model(self) -> None:
        for model in (PI_4B, PI_3A_PLUS):
            tall = PiBox("tall part", (30.0, 50.0), (10.0, 30.0), (0.0, 12.0))
            with self.subTest(model=model.name):
                self.assert_caught(
                    CONTRACT,
                    "tall part",
                    replace(model, parts=(*model.parts, tall)),
                )

    def test_the_pi_5_takes_a_low_heat_sink_but_not_the_makers_cooler(self) -> None:
        """Both stand on the processor, 2.4 mm above the Pi (maker's STEP file).

        The cooler is 9.4 mm from its foot to the top of its fan, measured in the 1:1
        drawing of its product brief (January 2026, page 5).
        """
        for height, fits in ((8.0, True), (9.4, False)):
            on_top = PiBox("cooler", (13.0, 53.0), (8.0, 38.0), (2.4, 2.4 + height))
            found = violations(replace(PI_5, parts=(*PI_5.parts, on_top)))
            with self.subTest(height=height):
                self.assertEqual(not found, fits)

    def test_parts_pass_each_other_only_with_room_between_their_heights(self) -> None:
        """The console pads hang down to z 21.4; the box below them ends short of it."""
        for room, caught in ((0.2, True), (0.4, False)):
            top = 21.4 - PI_TOP_FACE_Z_MM - room
            under_pads = PiBox("box", (80.0, 88.0), (-15.0, -10.0), (0.0, top))
            found = violations(replace(PI_3B, parts=(*PI_3B.parts, under_pads)))
            with self.subTest(room=room):
                self.assertEqual(
                    any("box" in line and "UART pad 2 below" in line for line in found),
                    caught,
                )


if __name__ == "__main__":
    unittest.main()
