"""Tests for shared board wiring and coordinate mappings."""

import unittest

from shared import dimensions, wiring
from shared.hall_banks import FILES, SquarePosition


class WiringTest(unittest.TestCase):
    def test_files_match_board_width(self):
        self.assertEqual(len(FILES), dimensions.GRID_COUNT)

    def test_square_names_round_trip(self):
        for rank in range(dimensions.GRID_COUNT):
            for file_index in range(dimensions.GRID_COUNT):
                position = SquarePosition(file_index, rank)
                self.assertEqual(wiring.parse_square(position.name), position)

    def test_square_position_rejects_invalid_names_and_coordinates(self):
        for name in ("", "I1", "A0", "A9", "Afoo"):
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "invalid square"),
            ):
                wiring.parse_square(name)
        with self.assertRaisesRegex(ValueError, "invalid square coordinates"):
            SquarePosition(-1, 0)

    def test_compact_banks_cover_all_inputs_and_addresses(self):
        banks = dimensions.HALL_BANKS
        self.assertEqual(len(banks), 8)
        members = [member for bank in banks for member in bank.members]
        self.assertEqual(len(members), 64)
        self.assertEqual(len(set(members)), 64)
        self.assertEqual({bank.address for bank in banks}, set(range(0x20, 0x28)))
        for bank in banks:
            self.assertEqual(len(bank.members), 8)
            # Four squares wide along X, where the ranks run, and two deep along Y.
            self.assertEqual(len({position.rank for position in bank.members}), 4)
            self.assertEqual(len({position.file_index for position in bank.members}), 2)
            self.assertEqual(
                sum(int(high) << bit for bit, high in enumerate(bank.straps)),
                bank.index,
            )

    def test_each_expander_reads_its_published_squares_in_channel_order(self):
        # Data sheet section 6, word for word: P0 to P7 of each address.
        expected = {
            0x20: "H1 H2 G1 G2 H3 H4 G3 G4",
            0x21: "H5 H6 G5 G6 H7 H8 G7 G8",
            0x22: "F1 F2 E1 E2 F3 F4 E3 E4",
            0x23: "F5 F6 E5 E6 F7 F8 E7 E8",
            0x24: "D1 D2 C1 C2 D3 D4 C3 C4",
            0x25: "D5 D6 C5 C6 D7 D8 C7 C8",
            0x26: "B1 B2 A1 A2 B3 B4 A3 A4",
            0x27: "B5 B6 A5 A6 B7 B8 A7 A8",
        }
        actual = {
            bank.address: " ".join(member.name for member in bank.members)
            for bank in dimensions.HALL_BANKS
        }
        self.assertEqual(actual, expected)

    def test_banks_are_labelled_by_their_opposite_corners(self):
        self.assertEqual(
            [bank.label for bank in dimensions.HALL_BANKS],
            ["H1-G4", "H5-G8", "F1-E4", "F5-E8", "D1-C4", "D5-C8", "B1-A4", "B5-A8"],
        )

    def test_led_link_nets_identify_both_squares(self):
        left = SquarePosition.parse("H1")
        right = SquarePosition.parse("H2")
        self.assertEqual(
            wiring.led_link_nets(left, right),
            ("LED_DATA_H1_TO_H2", "LED_CLOCK_H1_TO_H2"),
        )

    def test_square_mappings_are_bijective(self):
        positions = [
            SquarePosition(file_index, rank)
            for rank in range(dimensions.GRID_COUNT)
            for file_index in range(dimensions.GRID_COUNT)
        ]
        self.assertEqual(
            len({wiring.expander_of(position) for position in positions}),
            len(positions),
        )

    def test_expander_assignment_has_named_fields(self):
        assignment = wiring.expander_of(wiring.parse_square("G3"))

        self.assertEqual(assignment.bank, dimensions.HALL_BANKS[0])
        self.assertEqual(assignment.pin_index, 6)


if __name__ == "__main__":
    unittest.main()
