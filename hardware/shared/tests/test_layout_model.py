"""The collision model: the final layout is clean and each known mistake is caught.

Each fault below is a mistake that was made or considered during the design. A model that
misses one of them has a hole, so every test names the message it expects.
"""

import unittest
from dataclasses import replace
from itertools import combinations

from shared.dimensions import PI_3A_PLUS, PI_3B, PI_4B, PI_MODELS, PI_ZERO_2W, Rect
from shared.dimensions.layout_bodies import (
    CONTRACT,
    Body,
    BodyKind,
    Layout,
    fixed_bodies,
    pi_bodies,
)
from shared.dimensions.layout_model import checks, violations
from shared.dimensions.raspberry_pi import PiBox, PiModel
from shared.dimensions.shapes import Point
from shared.electronics.base import ComponentReference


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

    def test_the_model_holds_every_part(self) -> None:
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
            "screen standoff": 4,
            "UART pad": 6,
            "alignment mark": 6,
            "test pad": 12,
            "display cable": 1,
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
        found = violations(PI_3B, _screw_moved((110.0, -170.0), (144.0, -200.0)))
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
            _screw_moved((58.0, -215.0), (43.0, -200.0)),
            "screw hole (43, -200) to an opening",
        )

    def test_a_boss_under_the_display_cable(self) -> None:
        self.assert_caught(
            _screw_moved((58.0, -215.0), (48.0, -200.0)),
            "display cable to boss (48, -200)",
        )

    def test_a_boss_at_the_edge_of_the_screen_opening(self) -> None:
        self.assert_caught(
            _screw_moved((-62.0, -196.0), (-48.0, -200.0)),
            "board screw (-48, -200) to the screen opening",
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
        relief = replace(CONTRACT.plate_relief, y1=-195.0)
        self.assert_caught(replace(CONTRACT, plate_relief=relief), "under the plate")

    def test_a_plate_opening_that_pinches_the_glass(self) -> None:
        opening = CONTRACT.plate_screen_opening.grown(-0.3)
        self.assert_caught(
            replace(CONTRACT, plate_screen_opening=opening), "inside the plate opening"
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
        screws = (*CONTRACT.plate_screws, (0.0, -236.0))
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

    def test_a_foot_on_a_vent_a_screw_or_the_hatch(self) -> None:
        for foot, message in (
            ((116.0, -210.0), "to the vent at"),
            ((-39.0, -220.0), "to the screen screw"),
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

    def test_a_screen_post_away_from_its_standoff(self) -> None:
        posts = tuple((x + 0.4, y) for x, y in CONTRACT.screen_posts)
        self.assert_caught(
            replace(CONTRACT, screen_posts=posts), "to the hole in its post"
        )

    def test_cable_slack_that_reaches_the_pi(self) -> None:
        cable = replace(CONTRACT.cable_reserve, x1=80.0)
        self.assert_caught(replace(CONTRACT, cable_reserve=cable), "display cable")

    def test_a_card_without_room_to_leave(self) -> None:
        self.assert_caught(
            replace(CONTRACT, card_pocket_z_mm=(3.0, 9.0)),
            "card above and below in its pocket",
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


if __name__ == "__main__":
    unittest.main()
