"""One board's bag of loose parts, counted as data sheet section 1 counts it."""

import unittest

from shared.components import COMPONENTS, OFF_BOARD_COMPONENTS
from shared.kit import ALTERNATIVES, OFF_BOARD_QUANTITIES

_QUANTITIES = {
    "RASPBERRY_PI": 1,
    "MICRO_SD": 1,
    "POWER_SUPPLY": 1,
    "TOUCHSCREEN": 1,
    "DISPLAY_CABLE": 1,
    "POWER_SWITCH": 1,
    "ROCKER_LEAD": 1,
    "PI_SPACER": 4,
    "PI_SPACER_SCREW": 8,
    "PCB_SCREW": 20,
    "PCB_WASHER": 20,
    "PLATE_SCREW": 14,
    "THREADED_INSERT": 34,
    "SCREEN_SCREW": 4,
    "SCREEN_WASHER": 4,
    "SCREEN_SHIM": 16,
    "RUBBER_FOOT": 14,
    "LED_DIFFUSER": 64,
    "PIECE_MAGNET": 32,
}


class KitTest(unittest.TestCase):
    def test_quantities_match_the_data_sheet(self) -> None:
        self.assertEqual(dict(OFF_BOARD_QUANTITIES), _QUANTITIES)

    def test_every_off_board_part_is_counted_or_an_alternative(self) -> None:
        """A part added to the approved list cannot be forgotten in the kit."""
        self.assertEqual(
            {part.key for part in OFF_BOARD_COMPONENTS},
            set(OFF_BOARD_QUANTITIES) | set(ALTERNATIVES),
        )
        self.assertFalse(set(OFF_BOARD_QUANTITIES) & set(ALTERNATIVES))

    def test_an_alternative_replaces_a_part_of_the_kit(self) -> None:
        for key, replaced in ALTERNATIVES.items():
            self.assertIn(key, COMPONENTS)
            self.assertIn(replaced, OFF_BOARD_QUANTITIES)


if __name__ == "__main__":
    unittest.main()
