"""Chess names on the physical board: White sits at -X, so ranks run along X.

The golden tables are the board as built. A changed name here means firmware, labels and
schematic disagree about which square a sensor or LED belongs to.
"""

import unittest
from dataclasses import replace
from itertools import pairwise

from shared import dimensions
from shared.hall_banks import SquarePosition, square_at
from shared.squares import SquareLayout


class OrientationTest(unittest.TestCase):
    def test_corners_are_where_the_players_sit(self) -> None:
        # Column 0 is the lowest X (White), row 0 the lowest Y (the control strip).
        corners = {(0, 0): "H1", (7, 0): "H8", (7, 7): "A8", (0, 7): "A1"}
        for (column, row), name in corners.items():
            with self.subTest(corner=name):
                self.assertEqual(square_at(column, row).name, name)

    def test_corner_squares_sit_at_the_matching_board_positions(self) -> None:
        for name, centre in {
            "H1": (-140.0, -140.0),
            "H8": (140.0, -140.0),
            "A8": (140.0, 140.0),
            "A1": (-140.0, 140.0),
        }.items():
            with self.subTest(square=name):
                self.assertEqual(
                    dimensions.BOARD_SQUARES.by_name(name).centre_mm, centre
                )

    def test_every_physical_place_has_its_own_name_and_back(self) -> None:
        for column in range(8):
            for row in range(8):
                position = square_at(column, row)
                square = dimensions.BOARD_SQUARES.by_position(position)
                with self.subTest(square=position.name):
                    self.assertEqual(
                        (square.physical_column, square.physical_row), (column, row)
                    )

    def test_places_off_the_board_are_rejected(self) -> None:
        for column, row in ((-1, 0), (8, 0), (0, -1), (0, 8)):
            with (
                self.subTest(column=column, row=row),
                self.assertRaisesRegex(ValueError, "invalid square"),
            ):
                square_at(column, row)

    def test_drawn_rows_and_columns_follow_the_physical_ones(self) -> None:
        square = dimensions.BOARD_SQUARES.by_name("A1")
        self.assertEqual((square.row, square.column), (0, 0))
        square = dimensions.BOARD_SQUARES.by_name("H8")
        self.assertEqual((square.row, square.column), (7, 7))


class SquareLayoutTest(unittest.TestCase):
    def test_all_published_electrical_identities_are_stable(self) -> None:
        expected_led_order = """
            H1 H2 H3 H4 H5 H6 H7 H8 G8 G7 G6 G5 G4 G3 G2 G1
            F1 F2 F3 F4 F5 F6 F7 F8 E8 E7 E6 E5 E4 E3 E2 E1
            D1 D2 D3 D4 D5 D6 D7 D8 C8 C7 C6 C5 C4 C3 C2 C1
            B1 B2 B3 B4 B5 B6 B7 B8 A8 A7 A6 A5 A4 A3 A2 A1
        """.split()  # noqa: SIM905 - compact, reviewable golden data
        expected_sensor_order = """
            H1 H2 H3 H4 G1 G2 G3 G4 F1 F2 F3 F4 E1 E2 E3 E4
            H5 H6 H7 H8 G5 G6 G7 G8 F5 F6 F7 F8 E5 E6 E7 E8
            D1 D2 D3 D4 C1 C2 C3 C4 B1 B2 B3 B4 A1 A2 A3 A4
            D5 D6 D7 D8 C5 C6 C7 C8 B5 B6 B7 B8 A5 A6 A7 A8
        """.split()  # noqa: SIM905 - compact, reviewable golden data

        self.assertEqual(
            [square.name for square in dimensions.BOARD_SQUARES.led_chain],
            expected_led_order,
        )
        self.assertEqual(
            [
                dimensions.BOARD_SQUARES.by_position(
                    SquarePosition.parse(name)
                ).sensor_number
                for name in expected_sensor_order
            ],
            list(range(1, 65)),
        )

    def test_consecutive_leds_are_neighbours_on_the_board(self) -> None:
        chain = dimensions.BOARD_SQUARES.led_chain
        for sender, receiver in pairwise(chain):
            distance = abs(sender.centre_mm[0] - receiver.centre_mm[0]) + abs(
                sender.centre_mm[1] - receiver.centre_mm[1]
            )
            with self.subTest(link=f"{sender.name}-{receiver.name}"):
                self.assertEqual(distance, dimensions.SQUARE_SIZE_MM)

    def test_checkerboard_phase_is_stable(self) -> None:
        expected_dark_names = """
            A1 C1 E1 G1 B2 D2 F2 H2 A3 C3 E3 G3 B4 D4 F4 H4
            A5 C5 E5 G5 B6 D6 F6 H6 A7 C7 E7 G7 B8 D8 F8 H8
        """.split()  # noqa: SIM905 - compact, reviewable golden data

        self.assertEqual(
            sorted(square.name for square in dimensions.BOARD_SQUARES.dark_squares),
            sorted(expected_dark_names),
        )
        self.assertTrue(dimensions.BOARD_SQUARES.by_name("A1").is_dark)
        self.assertFalse(dimensions.BOARD_SQUARES.by_name("A2").is_dark)
        self.assertFalse(dimensions.BOARD_SQUARES.by_name("B1").is_dark)


class TopologyCheckTest(unittest.TestCase):
    """A layout that would wire two features to one place is refused."""

    def test_a_missing_square_is_refused(self) -> None:
        layout = dimensions.BOARD_SQUARES
        with self.assertRaisesRegex(ValueError, "one entry per board square"):
            replace(layout, squares=layout.squares[1:]).validate_topology()

    def test_a_square_named_twice_is_refused(self) -> None:
        layout = dimensions.BOARD_SQUARES
        twice = replace(layout.squares[0], position=layout.squares[1].position)
        with self.assertRaisesRegex(ValueError, "positions must be unique"):
            replace(layout, squares=(twice, *layout.squares[1:])).validate_topology()

    def test_two_squares_in_one_place_are_refused(self) -> None:
        layout = dimensions.BOARD_SQUARES
        stacked = replace(layout.squares[0], centre_mm=layout.squares[1].centre_mm)
        with self.assertRaisesRegex(ValueError, "centres must be unique"):
            replace(layout, squares=(stacked, *layout.squares[1:])).validate_topology()

    def test_two_leds_or_sensors_in_one_place_are_refused(self) -> None:
        layout = dimensions.BOARD_SQUARES
        first, second = layout.squares[:2]
        to_the_next = second.centre_mm[0] - first.centre_mm[0]
        for moved, message in (
            (
                replace(first, led_offset_mm=(13.0 + to_the_next, 13.0)),
                "LED positions must be unique",
            ),
            (
                replace(first, hall_offset_mm=(to_the_next, 0.0)),
                "Hall positions must be unique",
            ),
        ):
            with (
                self.subTest(message=message),
                self.assertRaisesRegex(ValueError, message),
            ):
                replace(
                    layout, squares=(moved, *layout.squares[1:])
                ).validate_topology()

    def test_a_square_of_another_grid_is_refused(self) -> None:
        layout = dimensions.BOARD_SQUARES
        other = replace(layout.squares[0], grid_count=9)
        with self.assertRaisesRegex(ValueError, "LED chain indices"):
            replace(layout, squares=(other, *layout.squares[1:])).validate_topology()


class BuildTest(unittest.TestCase):
    def test_offsets_run_right_and_up_from_the_centre_of_the_square(self) -> None:
        layout = self._build(8)
        corner = layout.by_name("H1")
        self.assertEqual(corner.centre_mm, (-35.0, -35.0))
        self.assertEqual(corner.led_position_mm, (-34.0, -33.0))
        self.assertEqual(corner.hall_position_mm, (-32.0, -39.0))

    def test_only_an_eight_by_eight_board_is_built(self) -> None:
        for grid_count in (7, 9):
            with (
                self.subTest(grid_count=grid_count),
                self.assertRaisesRegex(ValueError, "exactly 8x8"),
            ):
                self._build(grid_count)

    def _build(self, grid_count: int) -> SquareLayout:
        return SquareLayout.build(
            grid_count=grid_count,
            square_size=10.0,
            playing_span=80.0,
            led_offset_mm=(1.0, 2.0),
            hall_offset_mm=(3.0, -4.0),
        )


if __name__ == "__main__":
    unittest.main()
