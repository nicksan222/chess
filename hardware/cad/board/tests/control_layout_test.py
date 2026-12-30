"""The board is controlled by its screen and one power switch; both must be in reach."""

import unittest

from shared import dimensions as d
from shared.components.power_supply import USB_C_PLUG_BODY_MM
from shared.components.power_switch import ROCKER_FACE_MM
from shared.electronics.references import ComponentReference

# Room for a fingertip between the switch and the plug beside it.
_FINGER_MM = 15.0


class ScreenPlaceTest(unittest.TestCase):
    def test_the_screen_lies_in_the_middle_of_the_strip_beside_the_squares(
        self,
    ) -> None:
        """Both players see and reach it equally well."""
        opening = d.TILE_PLATE_SCREEN_OPENING_MM
        self.assertAlmostEqual(d.SCREEN_CENTER_MM[0], 0.0)
        # The maker's drawing puts the glass this far beside the middle of the module.
        self.assertAlmostEqual(opening.centre_mm[0], -0.02)
        self.assertAlmostEqual(
            opening.centre_mm[1], -(d.PLAYING_SPAN_MM + d.PANEL_STRIP_DEPTH_MM) / 2.0
        )
        line_around_the_squares = d.TILE_PLATE_GROOVE_WIDTH_MM / 2.0
        self.assertLess(opening.y1, -d.PLAYING_SPAN_MM / 2.0 - line_around_the_squares)
        self.assertGreater(opening.y0, d.TILE_PLATE_OUTLINE_MM.y0)

    def test_the_plate_covers_nothing_of_the_glass(self) -> None:
        opening, glass = d.TILE_PLATE_SCREEN_OPENING_MM, d.SCREEN_GLASS_MM
        self.assertGreater(glass.x0, opening.x0)
        self.assertLess(glass.x1, opening.x1)
        self.assertGreater(glass.y0, opening.y0)
        self.assertLess(glass.y1, opening.y1)


class FrontWallTest(unittest.TestCase):
    """Switch and power socket share the wall beside the strip."""

    def test_a_finger_reaches_the_switch_beside_the_plug(self) -> None:
        socket = d.STRIP_PLACEMENTS[ComponentReference.POWER_INPUT].centre_mm[0]
        switch = d.CASE_ROCKER_APERTURE_CENTER_X_MM
        between = abs(socket - switch) - (USB_C_PLUG_BODY_MM[0] + ROCKER_FACE_MM[0]) / 2
        self.assertGreater(between, _FINGER_MM)

    def test_both_open_through_the_wall_inside_its_length_and_height(self) -> None:
        x0, x1 = d.CASE_OUTLINE_MM.x0, d.CASE_OUTLINE_MM.x1
        half = ROCKER_FACE_MM[0] / 2.0
        for low, high in (
            d.CASE_USB_OPENING_X_MM,
            (
                d.CASE_ROCKER_APERTURE_CENTER_X_MM - half,
                d.CASE_ROCKER_APERTURE_CENTER_X_MM + half,
            ),
        ):
            self.assertGreater(low, x0 + d.CASE_OUTER_RADIUS_MM)
            self.assertLess(high, x1 - d.CASE_OUTER_RADIUS_MM)
        reach = ROCKER_FACE_MM[2] / 2.0
        self.assertGreater(d.CASE_ROCKER_APERTURE_CENTER_Z_MM - reach, 0.0)
        self.assertLess(
            d.CASE_ROCKER_APERTURE_CENTER_Z_MM + reach, d.TILE_PLATE_UNDERSIDE_Z_MM
        )


if __name__ == "__main__":
    unittest.main()
