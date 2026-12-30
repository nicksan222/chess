"""The final hardware's sizes, written out once more as the data sheet states them.

Role: the PCB and CAD domains read these values from `shared/dimensions`. The expected
numbers are literals on purpose: a change here is a change to a part that is ordered or
printed, so it must be made knowingly in both places. How the parts fit each other is
tested in `test_layout_model.py` and `test_validation.py`.
"""

import math
import unittest

from shared import dimensions as d
from shared.components.display_ribbon import (
    DISPLAY_RIBBON_HOUSING_MM,
    DISPLAY_RIBBON_LENGTH_MM,
    DISPLAY_RIBBON_WIRE_DIAMETER_MM,
)
from shared.components.pcb_screw import PCB_SCREW_THREAD_DIAMETER_MM
from shared.components.pi_spacer import PI_SPACER_LENGTH_MM
from shared.components.plate_screw import PLATE_SCREW_HEAD_DIAMETER_MM
from shared.dimensions.layout_bodies import CONTRACT, ribbon_plugs


class BoardTest(unittest.TestCase):
    """The approved circuit board."""

    def test_outline_and_openings(self) -> None:
        self.assertEqual(d.PCB_SIZE_MM, (320.0, 400.0, 1.55))
        self.assertEqual(d.PCB_OUTLINE_MM, d.Rect(-160.0, 160.0, -240.0, 160.0))
        self.assertEqual(d.PCB_SCREEN_OPENING_MM, d.Rect(-51.0, 51.0, -230.0, -170.0))
        self.assertEqual(d.PCB_PI_OPENING_MM, d.Rect(66.0, 91.0, -235.0, -180.0))
        self.assertEqual(d.PCB_OPENING_CORNER_RADIUS_MM, 1.5)
        self.assertEqual(d.PCB_COPPER_EDGE_CLEARANCE_MM, 0.5)
        self.assertEqual(d.PCB_PART_EDGE_CLEARANCE_MM, 2.5)
        self.assertEqual(d.PCB_BOTTOM_EDGE_KEEPOUT_MM, 3.2)
        self.assertEqual(
            d.ANTENNA_KEEPOUTS_MM,
            (
                d.Rect(143.0, 160.0, -229.0, -212.0),
                d.Rect(116.0, 139.0, -214.0, -203.0),
            ),
        )

    def test_holes(self) -> None:
        self.assertEqual(d.PCB_MOUNTING_HOLE_DIAMETER_MM, 4.2)
        self.assertEqual(d.PCB_SCREW_COPPER_KEEPOUT_RADIUS_MM, 5.5)
        grid = {(x, y) for x in (-120, -40, 40, 120) for y in (-120, -40, 40, 120)}
        strip = {(-144, -200), (-62, -196), (58.5, -169), (110, -170)}
        self.assertEqual(set(d.PCB_SUPPORT_POSITIONS_MM), grid | strip)
        self.assertEqual(len(d.PCB_SUPPORT_POSITIONS_MM), 20)
        self.assertEqual(d.PI_SPACER_HOLE_DIAMETER_MM, 2.7)
        self.assertEqual(
            set(d.PI_SPACER_POSITIONS_MM),
            {(x, y) for x in (94, 152) for y in (-232, -209, -183)},
        )

    def test_a_washer_at_the_edge_of_its_hole_stays_in_the_copper_keepout(self) -> None:
        self.assertAlmostEqual(d.PCB_WASHER_REACH_MM, 5.2)
        self.assertLess(d.PCB_WASHER_REACH_MM, d.PCB_SCREW_COPPER_KEEPOUT_RADIUS_MM)

    def test_each_sensor_lies_flat_in_the_centre_of_its_square(self) -> None:
        self.assertEqual(d.HALL_SENSOR_POSITION_MM, (0.0, 0.0))
        self.assertEqual(d.HALL_SENSOR_STANDOFF_MM, 0.0)
        self.assertEqual(d.HALL_BYPASS_OFFSET_MM, (0.0, -2.4))

    def test_the_expanders_lie_with_their_long_side_along_y(self) -> None:
        self.assertEqual(d.EXPANDER_BODY_MM, (4.4, 5.0, 1.2))
        self.assertEqual(d.EXPANDER_POSITIONS_BY_BANK_MM["H1-G4"], (-80.0, -118.0))


class StackTest(unittest.TestCase):
    """Heights from the outside of the case floor."""

    def test_heights(self) -> None:
        self.assertEqual((d.CASE_HEIGHT_MM, d.CASE_FLOOR_MM), (30.0, 3.0))
        self.assertAlmostEqual(d.PCB_UNDERSIDE_Z_MM, 21.45)
        self.assertAlmostEqual(d.PCB_TOP_Z_MM, 23.0)
        self.assertAlmostEqual(d.TILE_PLATE_UNDERSIDE_Z_MM, 27.0)
        self.assertAlmostEqual(d.CASE_CAVITY_HEIGHT_MM, 18.45)
        self.assertAlmostEqual(d.SCREEN_GLASS_FRONT_Z_MM, 29.8)
        self.assertAlmostEqual(d.SCREEN_MODULE_BACK_Z_MM, 23.9)


class ScreenTest(unittest.TestCase):
    def test_the_module_lies_with_its_pins_at_the_left_end(self) -> None:
        """Turned by half a turn it would show its picture upside down to White."""
        self.assertEqual(d.SCREEN_CENTER_MM, (0.0, -200.0))
        first_pin, last_pin = (
            d.screen_on_board_xy((2.0, y)) for y in (44.26, 44.26 - 13 * 2.54)
        )
        for actual, expected in zip(
            (*first_pin, *last_pin), (-47.0, -183.49, -47.0, -216.51), strict=True
        ):
            self.assertAlmostEqual(actual, expected)

    def test_glass_and_picture(self) -> None:
        glass = d.SCREEN_GLASS_MM
        for actual, expected in zip(
            (glass.x0, glass.x1, glass.y0, glass.y1),
            (-42.5, 42.46, -227.75, -172.25),
            strict=True,
        ):
            self.assertAlmostEqual(actual, expected)
        self.assertAlmostEqual(d.SCREEN_PICTURE_CENTRE_MM[0], 2.63)
        self.assertAlmostEqual(d.SCREEN_PICTURE_CENTRE_MM[1], -200.0)

    def test_posts_stand_under_the_holes(self) -> None:
        self.assertEqual(
            sorted(d.SCREEN_POST_POSITIONS_MM),
            [(x, y) for x in (-46.0, 46.0) for y in (-224.75, -175.25)],
        )
        self.assertAlmostEqual(d.SCREEN_POST_TOP_Z_MM, 23.9)
        self.assertEqual(d.SCREEN_POST_DIAMETER_MM, 8.0)
        self.assertEqual(d.SCREEN_POST_BASE_DIAMETER_MM, 10.6)
        self.assertEqual(d.SCREEN_POST_BASE_TOP_Z_MM, 20.4)

    def test_the_slack_of_the_ribbon_has_its_own_space(self) -> None:
        self.assertEqual(d.SCREEN_CABLE_RESERVE_MM, d.Rect(-48.3, 38.3, -217.8, -182.2))
        self.assertEqual(d.SCREEN_CABLE_RESERVE_Z_MM, (3.8, 21.0))


class PlateTest(unittest.TestCase):
    """The approved plate."""

    def test_outline_and_strip(self) -> None:
        self.assertEqual(d.TILE_PLATE_SIZE_MM, (339.6, 419.6, 3.0))
        self.assertEqual(d.TILE_PLATE_GAP_PER_SIDE_MM, 0.9)
        opening = d.TILE_PLATE_SCREEN_OPENING_MM
        for actual, expected in zip(
            (opening.x0, opening.x1, opening.y0, opening.y1),
            (-43.1, 43.06, -228.35, -171.65),
            strict=True,
        ):
            self.assertAlmostEqual(actual, expected)
        self.assertEqual(d.TILE_PLATE_SCREEN_OPENING_RADIUS_MM, 0.5)
        self.assertEqual(d.TILE_PLATE_PI_RELIEF_MM, d.Rect(65.4, 91.9, -235.5, -179.1))
        self.assertEqual(d.TILE_PLATE_PI_RELIEF_DEPTH_MM, 1.0)

    def test_the_pockets_over_the_ends_of_the_screen(self) -> None:
        *heads, pin_end, touch_cable = d.TILE_PLATE_SCREEN_POCKETS_MM
        self.assertEqual(
            heads,
            [(d.Circle(x, y, 4.0), 1.0) for x, y in d.SCREEN_POST_POSITIONS_MM],
        )
        for (shape, depth), corners, expected_depth in (
            # Open towards the glass, so no rib stands over the cable of the LCD panel.
            (pin_end, (-49.2, -41.4, -222.05, -181.3), 1.4),
            (touch_cable, (-44.98, -41.5, -218.17, -212.33), 1.8),
        ):
            assert isinstance(shape, d.Rect)
            self.assertEqual(depth, expected_depth)
            for actual, expected in zip(
                (shape.x0, shape.x1, shape.y0, shape.y1), corners, strict=True
            ):
                self.assertAlmostEqual(actual, expected)

    def test_playing_area(self) -> None:
        self.assertEqual(d.TILE_PLATE_LED_POCKET_MM, (6.2, 6.2, 1.0))
        self.assertEqual(
            (d.TILE_PLATE_GROOVE_WIDTH_MM, d.TILE_PLATE_GROOVE_DEPTH_MM), (1.0, 1.0)
        )
        self.assertEqual(d.TILE_PLATE_LED_WINDOW_MM, (4.6, 4.6))
        self.assertEqual(d.LED_EMITTER_WINDOW_MM, (4.0, 4.0))
        self.assertEqual(d.LED_PACKAGE_CLEARANCE_PER_SIDE_MM, 0.2)
        self.assertEqual(d.TILE_PLATE_LIGHT_SKIN_MM, 0.4)
        self.assertEqual(d.TILE_PLATE_DARK_SQUARE_DEPTH_MM, 0.4)
        self.assertEqual(d.TILE_PLATE_THINNEST_SKIN_MM, 1.6)

    def test_the_ring_foot_of_a_piece_fits_its_channel(self) -> None:
        self.assertEqual(
            (
                d.TILE_PLATE_PIECE_SEAT_SIDE_MM,
                d.TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM,
                d.TILE_PLATE_PIECE_SEAT_DEPTH_MM,
            ),
            (18.0, 14.0, 1.0),
        )
        self.assertEqual(
            (
                d.PIECE_LOCATING_FOOT_SIDE_MM,
                d.PIECE_LOCATING_FOOT_INNER_SIDE_MM,
                d.PIECE_LOCATING_FOOT_HEIGHT_MM,
            ),
            (17.5, 14.5, 0.6),
        )

    def test_screws(self) -> None:
        corners = {(x, y) for x in (-164.4, 0, 164.4) for y in (-244.4, -40, 164.4)}
        sides = {(x, y) for x in (-164.4, 164.4) for y in (-142, 62)}
        self.assertEqual(
            set(d.TILE_PLATE_SCREW_POSITIONS_MM), (corners - {(0, -40)}) | sides
        )
        self.assertEqual(len(d.TILE_PLATE_SCREW_POSITIONS_MM), 12)
        self.assertEqual(d.TILE_PLATE_SCREW_SLOT_MM, (3.4, 5.0))
        self.assertEqual(d.TILE_PLATE_SCREW_RECESS_MM, (6.2, 7.8, 1.7))
        self.assertAlmostEqual(d.TILE_PLATE_SCREW_SEAT_MM, 1.3)
        self.assertAlmostEqual(d.TILE_PLATE_SCREW_HEAD_TOP_BELOW_SURFACE_MM, 0.05)


class CaseTest(unittest.TestCase):
    """The approved case."""

    def test_outline_and_supports(self) -> None:
        self.assertEqual(d.CASE_OUTER_SIZE_MM, (346.0, 426.0, 30.0))
        self.assertEqual((d.CASE_OUTER_RADIUS_MM, d.PCB_POCKET_RADIUS_MM), (2.2, 0.0))
        self.assertEqual(d.PCB_POCKET_CLEARANCE_MM, 0.7)
        self.assertEqual(d.CASE_PCB_LEDGE_OVERLAP_MM, 2.5)
        self.assertAlmostEqual(d.CASE_RIM_WALL_MM, 2.3)
        self.assertEqual(d.PCB_SUPPORT_BOSS_DIAMETER_MM, 7.6)
        self.assertEqual(
            (d.CASE_INSERT_HOLE_DIAMETER_MM, d.CASE_INSERT_HOLE_DEPTH_MM), (4.0, 8.0)
        )

    def test_front_wall(self) -> None:
        self.assertEqual(d.CASE_USB_OPENING_X_MM, (-82.5, -67.5))
        self.assertEqual(d.CASE_USB_OPENING_Z_MM, (14.95, 24.45))
        self.assertEqual(d.CASE_ROCKER_APERTURE_CENTER_X_MM, -110.0)
        self.assertEqual(d.CASE_ROCKER_APERTURE_CENTER_Z_MM, 11.0)
        self.assertAlmostEqual(d.CASE_ROCKER_APERTURE_MM[0], 19.5)
        self.assertAlmostEqual(d.CASE_ROCKER_APERTURE_MM[1], 13.0)
        self.assertEqual(d.CASE_ROCKER_PANEL_THICKNESS_MM, 1.6)
        self.assertAlmostEqual(d.CASE_ROCKER_POCKET_WIDTH_MM, 122.25 - 97.75)
        self.assertEqual(d.CASE_ROCKER_POCKET_Z_MM[0], 3.0)
        self.assertAlmostEqual(d.CASE_ROCKER_POCKET_Z_MM[1], 18.95)
        self.assertEqual(d.CASE_OUTLET_SLOTS_X_MM, ((48.0, 66.0), (150.0, 157.0)))
        self.assertEqual(d.CASE_OUTLET_SLOT_Z_MM, (6.0, 18.0))

    def test_card_hatch(self) -> None:
        self.assertEqual(d.CASE_HATCH_OPENING_MM, d.Rect(141.0, 171.0, -229.5, -200.5))
        self.assertEqual(d.CASE_HATCH_COVER_MM, d.Rect(138.0, 172.0, -237.0, -193.0))
        self.assertEqual(d.CASE_HATCH_COVER_THICKNESS_MM, 2.0)
        self.assertEqual(d.CASE_HATCH_SCREW_HOLE_DIAMETER_MM, 3.4)
        self.assertEqual(
            d.CASE_HATCH_SCREW_POSITIONS_MM, ((165.2, -234.0), (165.2, -196.0))
        )
        self.assertEqual(d.CASE_CARD_POCKET_Z_MM, (3.0, 13.5))
        self.assertEqual(d.CASE_CARD_LEDGE_CUT_MM, d.Rect(157.5, 160.7, -230.0, -200.0))
        self.assertAlmostEqual(d.CASE_CARD_LEDGE_CUT_Z_MM[0], 13.5)
        self.assertAlmostEqual(d.CASE_CARD_LEDGE_CUT_Z_MM[1], 21.45)

    def test_vents_feet_and_finger_notches(self) -> None:
        self.assertEqual(len(d.CASE_VENTS_MM), 6)
        for index, vent in enumerate(d.CASE_VENTS_MM):
            self.assertEqual(
                vent, d.Rect(96.0, 136.0, -230.0 + 8 * index, -227.0 + 8 * index)
            )
        edge = {(x, y) for x in (-161, 0, 161) for y in (-244, -40, 164)} - {(0, -40)}
        middle = {(x, y) for x in (-40, 40) for y in (-40, 40)}
        self.assertEqual(
            set(d.CASE_FOOT_POSITIONS_MM), edge | middle | {(-20, -200), (20, -200)}
        )
        self.assertEqual(len(d.CASE_FOOT_POSITIONS_MM), 14)
        self.assertEqual(
            d.CASE_FINGER_NOTCHES_MM,
            (
                d.Rect(-47.5, -32.5, -253.0, -248.0),
                d.Rect(32.5, 47.5, -253.0, -248.0),
            ),
        )
        self.assertEqual(d.CASE_FINGER_NOTCH_BOTTOM_Z_MM, 25.0)


class PartsInTheirPlacesTest(unittest.TestCase):
    """A part of another size needs another recess, reserve or standing height."""

    def test_a_plate_screw_head_fits_its_recess_and_not_its_slot(self) -> None:
        width, length, _ = d.TILE_PLATE_SCREW_RECESS_MM
        slot_width, slot_length = d.TILE_PLATE_SCREW_SLOT_MM
        self.assertGreaterEqual(width - PLATE_SCREW_HEAD_DIAMETER_MM, 0.4)
        self.assertGreater(PLATE_SCREW_HEAD_DIAMETER_MM, slot_length)
        self.assertGreater(slot_width, PCB_SCREW_THREAD_DIAMETER_MM)
        # Screw and plate move together, so the recess is as much longer as the slot.
        self.assertAlmostEqual(length - width, slot_length - slot_width)

    def test_the_spacers_are_as_long_as_the_socket_stands_high(self) -> None:
        """Longer ones would keep the Pi's pins from reaching the end of the socket."""
        slack = d.PI_BOARD_TO_BOARD_MM - PI_SPACER_LENGTH_MM
        self.assertGreaterEqual(slack, 0.0)
        self.assertLessEqual(slack, 0.1)

    def test_the_ribbon_fits_its_reserve_and_reaches_across_it(self) -> None:
        """Its housings lie at the ends of the space, and the rest hangs in between."""
        width, depth = d.SCREEN_CABLE_RESERVE_MM.size_mm
        self.assertGreaterEqual(depth, DISPLAY_RIBBON_HOUSING_MM[0])
        self.assertGreater(DISPLAY_RIBBON_LENGTH_MM, 1.5 * width)
        _, plug = ribbon_plugs(CONTRACT)
        top_of_the_wires = sum(plug.z_mm) / 2.0 + DISPLAY_RIBBON_WIRE_DIAMETER_MM / 2.0
        self.assertLess(top_of_the_wires, d.SCREEN_CABLE_RESERVE_Z_MM[1])

    def test_the_square_corners_of_the_glass_clear_the_plate_opening(self) -> None:
        """A rounded corner of the opening comes closer to them than its sides do."""
        radius = d.TILE_PLATE_SCREEN_OPENING_RADIUS_MM
        gap = d.SCREEN_GLASS_MM.x0 - d.TILE_PLATE_SCREEN_OPENING_MM.x0
        self.assertAlmostEqual(gap, 0.6)
        self.assertGreater(radius - math.hypot(radius - gap, radius - gap), 0.35)


class PrintingTest(unittest.TestCase):
    def test_the_service_volume_takes_every_part_and_the_desktop_bed_does_not(
        self,
    ) -> None:
        self.assertEqual(d.REFERENCE_SERVICE_BUILD_VOLUME_MM, (600.0, 500.0, 500.0))
        self.assertEqual(len(d.PRINTED_PART_SIZES_MM), 3)
        for part in d.PRINTED_PART_SIZES_MM:
            self.assertTrue(
                d.fits_build_volume(part, d.REFERENCE_SERVICE_BUILD_VOLUME_MM)
            )
        self.assertFalse(
            d.fits_build_volume(
                d.CASE_OUTER_SIZE_MM, d.REFERENCE_DESKTOP_BUILD_VOLUME_MM
            )
        )

    def test_a_part_fits_when_turned_but_not_into_the_bed_margin(self) -> None:
        volume = (600.0, 500.0, 400.0)
        self.assertEqual(d.usable_build_volume(volume), (590.0, 490.0, 390.0))
        self.assertTrue(d.fits_build_volume((390.0, 590.0, 490.0), volume))
        self.assertFalse(d.fits_build_volume((390.5, 590.0, 490.0), volume))

    def test_small_parts_keep_their_own_fit_clearance(self) -> None:
        self.assertEqual(d.FDM_MAX_FIT_CLEARANCE_MM, 0.5)
        self.assertGreater(d.PCB_POCKET_CLEARANCE_MM, d.FDM_MAX_FIT_CLEARANCE_MM)


class PiTransformTest(unittest.TestCase):
    """J1 is placed from these points, so they are pinned to the drawings.

    Pin 1 at the microSD end and the odd row nearer the Pi centre fail if the transform
    were mirrored in X or Y, the mistake that would put 5 V on a 3.3 V pin.
    """

    def test_header_pins_follow_the_data_sheet_formula(self) -> None:
        for pin in range(1, 41):
            with self.subTest(pin=pin):
                x, y = d.pi_header_pin_xy(pin)
                self.assertAlmostEqual(x, 147.13 - 2.54 * ((pin - 1) // 2))
                self.assertAlmostEqual(y, -230.73 if pin % 2 else -233.27)

    def test_the_card_end_faces_the_right_hand_wall_on_every_model(self) -> None:
        for model in d.PI_MODELS:
            with self.subTest(model=model.name):
                card = d.pi_on_board_rect(model.card, model)
                self.assertGreater(card.x1, d.pi_header_pin_xy(1)[0])
                self.assertGreater(d.pi_header_pin_xy(1)[0], d.pi_header_pin_xy(39)[0])

    def test_the_six_models_and_their_spacers(self) -> None:
        self.assertEqual(
            [(model.name, model.board_mm) for model in d.PI_MODELS],
            [
                ("Raspberry Pi 3 Model B", (85.0, 56.0)),
                ("Raspberry Pi 3 Model B+", (85.0, 56.0)),
                ("Raspberry Pi 4 Model B", (85.0, 56.0)),
                ("Raspberry Pi 3 Model A+", (65.0, 56.0)),
                ("Raspberry Pi Zero 2 W", (65.0, 30.0)),
                ("Raspberry Pi 5", (85.0, 56.0)),
            ],
        )
        self.assertIs(d.PI_REFERENCE_MODEL, d.PI_4B)
        for model in d.PI_MODELS:
            rear = -209.0 if model is d.PI_ZERO_2W else -183.0
            self.assertEqual(
                set(d.pi_spacer_positions(model)),
                {(x, y) for x in (94.0, 152.0) for y in (-232.0, rear)},
            )

    def test_the_tall_sockets_reach_the_height_in_the_data_sheet(self) -> None:
        self.assertAlmostEqual(d.PI_BOARD_TO_BOARD_MM, 11.04)
        self.assertAlmostEqual(d.PI_TOP_FACE_Z_MM, 10.41)
        for model, top in ((d.PI_3B, 26.41), (d.PI_4B, 26.41), (d.PI_5, 26.61)):
            with self.subTest(model=model.name):
                sockets = next(box for box in model.parts if "Ethernet" in box.name)
                self.assertAlmostEqual(d.pi_on_board_z(sockets)[1], top)

    def test_pins_outside_one_to_forty_are_rejected(self) -> None:
        for pin in (0, 41):
            with self.subTest(pin=pin), self.assertRaises(ValueError):
                d.pi_header_pin_xy(pin)


class UnverifiedDimensionsTest(unittest.TestCase):
    """The unverified list feeds the PCB release gate, so it must stay truthful."""

    def test_every_flagged_name_is_a_real_shared_dimension(self) -> None:
        for name, reason in d.UNVERIFIED_DIMENSIONS.items():
            with self.subTest(name=name):
                self.assertTrue(hasattr(d, name))
                self.assertTrue(reason)


class RemovedPartsTest(unittest.TestCase):
    def test_no_dimension_of_a_removed_part_is_left(self) -> None:
        gone = {"BUTTON", "BUTTONS", "OLED", "JACK", "FUSE", "HARNESS", "REAR"}
        for name in dir(d):
            self.assertFalse(gone & set(name.split("_")), name)


if __name__ == "__main__":
    unittest.main()
