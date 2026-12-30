"""Every rule of `validate()` rejects a set of dimensions that breaks it.

Each case changes one or two values the way a wrong edit would and names the message that
must appear, so a rule that stops working is noticed here and not on a printed part.
"""

import unittest
from collections.abc import Callable, Mapping
from dataclasses import replace
from unittest.mock import patch

from shared.dimensions import BOARD_SQUARES, PI_MODELS, validation
from shared.dimensions.layout_bodies import CONTRACT
from shared.dimensions.raspberry_pi import PiModel
from shared.dimensions.shapes import Circle, Rect

Fault = tuple[Callable[[], None], Mapping[str, object], str]

_BOARD_FORMAT: tuple[Fault, ...] = (
    (validation.validate_board_format, {"GRID_COUNT": 7}, "eight squares by eight"),
    (
        validation.validate_board_format,
        {"PLAYING_SPAN_MM": 319.0},
        "eight squares by eight",
    ),
    (
        validation.validate_board_format,
        {"SQUARE_SIZE_MM": 60.0, "PLAYING_SPAN_MM": 480.0},
        "Square size",
    ),
    (
        validation.validate_board_format,
        {"PCB_SIZE_MM": (320.0, 460.0, 1.55)},
        "compact product range",
    ),
    (validation.validate_board_format, {"CASE_HEIGHT_MM": 80.0}, "too tall"),
    (
        validation.validate_board_format,
        {"PRINTED_PART_SIZES_MM": ((700.0, 426.0, 30.0),)},
        "exceeds the service",
    ),
)
_PLAYING_AREA: tuple[Fault, ...] = (
    (
        validation.validate_playing_area,
        {"LED_POSITION_MM": (17.0, 12.0)},
        "neighbouring square",
    ),
    (
        validation.validate_playing_area,
        {"HALL_SENSOR_BODY_MM": (39.5, 2.0)},
        "within one square",
    ),
    (
        validation.validate_playing_area,
        {"BOARD_SQUARES": replace(BOARD_SQUARES, squares=BOARD_SQUARES.squares[1:])},
        "one entry per board square",
    ),
    (
        validation.validate_playing_area,
        {"EXPANDER_BODY_MM": (4.4, 5.0, 4.5)},
        "foul a component",
    ),
    (
        validation.validate_playing_area,
        {"HALL_SENSOR_STANDOFF_MM": 3.0},
        "foul a component",
    ),
    (
        validation.validate_playing_area,
        {"EXPANDER_POSITIONS_BY_BANK_MM": {"A": (0.0, 0.0), "B": (0.0, 0.0)}},
        "need eight positions",
    ),
    (
        validation.validate_playing_area,
        {"EXPANDER_OFFSET_MM": (0.0, -2.0)},
        "row of LED links",
    ),
)
_PLATE: tuple[Fault, ...] = (
    (
        validation.validate_printable_minimums,
        {"TILE_PLATE_PI_RELIEF_DEPTH_MM": 2.5},
        "plate over the Pi",
    ),
    (
        validation.validate_printable_minimums,
        {"PCB_SUPPORT_BOSS_DIAMETER_MM": 6.0},
        "support boss wall",
    ),
    (
        validation.validate_printable_minimums,
        {"CASE_FLOOR_MM": 0.8},
        "case floor",
    ),
    (
        validation.validate_printable_minimums,
        {"CASE_RIM_WALL_MM": 0.6},
        "case rim",
    ),
    (
        validation.validate_printable_minimums,
        {"CASE_FRAME_WIDTH_MM": 0.6},
        "case frame",
    ),
    (
        validation.validate_printable_minimums,
        {"TILE_PLATE_THICKNESS_MM": 0.6},
        "plate thickness",
    ),
    (
        validation.validate_printable_minimums,
        {"TILE_PLATE_GROOVE_WIDTH_MM": 0.6},
        "plate groove",
    ),
    (
        validation.validate_printable_minimums,
        {"SCREEN_POST_DIAMETER_MM": 7.1},
        "screen post wall",
    ),
    (
        validation.validate_printable_minimums,
        {"TILE_PLATE_SCREEN_POCKETS_MM": ((Circle(0.0, 0.0, 1.0), 2.5),)},
        "plate over the ends of the screen",
    ),
    (
        validation.validate_printable_minimums,
        {
            "TILE_PLATE_SCREEN_POCKETS_MM": (
                (Circle(0.0, 0.0, 4.0), 1.0),
                (Rect(-4.0, 4.0, 4.0, 20.0), 1.0),
            )
        },
        "plate between two hollows at the screen",
    ),
    (
        validation.validate_printable_minimums,
        {"CASE_HATCH_COVER_THICKNESS_MM": 0.8},
        "hatch cover",
    ),
    (
        validation.validate_plate,
        {"TILE_PLATE_LED_POCKET_MM": (5.5, 5.5, 1.0)},
        "largest LED package",
    ),
    (
        validation.validate_plate,
        {"TILE_PLATE_LED_WINDOW_MM": (3.0, 3.0)},
        "whole emitter",
    ),
    (
        validation.validate_plate,
        {"TILE_PLATE_LED_WINDOW_MM": (5.8, 5.8)},
        "surrounding roof",
    ),
    (
        validation.validate_plate,
        {"LED_DIFFUSER_SIDE_MM": 7.0},
        "Diffuser film",
    ),
    (
        validation.validate_plate,
        {"TILE_PLATE_GROOVE_DEPTH_MM": 1.6},
        "too thin under a dark square or a groove",
    ),
    (
        validation.validate_plate,
        {"TILE_PLATE_DIFFUSER_SKIN_MM": 1.9},
        "too thin under a dark square or a groove",
    ),
)
_PIECE_SEATS: tuple[Fault, ...] = (
    (
        validation.validate_piece_seats,
        {"PIECE_LOCATING_FOOT_HEIGHT_MM": 1.0},
        "without bottoming out",
    ),
    (
        validation.validate_piece_seats,
        {"TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM": 0.0},
        "positive center island",
    ),
    (
        validation.validate_piece_seats,
        {"PIECE_LOCATING_FOOT_INNER_SIDE_MM": 16.8},
        "printable widths",
    ),
    (
        validation.validate_piece_seats,
        {"TILE_PLATE_PIECE_SEAT_INNER_SIDE_MM": 16.5},
        "printable widths",
    ),
    (
        validation.validate_piece_seats,
        {"PIECE_LOCATING_FOOT_INNER_SIDE_MM": 13.5},
        "clear its center island",
    ),
    (
        validation.validate_piece_seats,
        {"PIECE_LOCATING_FOOT_SIDE_MM": 18.0},
        "printable side clearance",
    ),
    (
        validation.validate_piece_seats,
        {"TILE_PLATE_PIECE_SEAT_DEPTH_MM": 2.0},
        "solid floor above the sensor",
    ),
    (
        validation.validate_piece_seats,
        {"TILE_PLATE_DARK_SQUARE_DEPTH_MM": 0.5},
        "solid floor above the sensor",
    ),
    (
        validation.validate_piece_seats,
        {"LED_POSITION_MM": (12.0, 12.0)},
        "overlaps the LED pocket",
    ),
)
_BOARD_IN_CASE: tuple[Fault, ...] = (
    (
        validation.validate_board_pocket,
        {"CASE_PCB_LEDGE_OVERLAP_MM": 1.0},
        "does not support every board edge",
    ),
    (
        validation.validate_board_pocket,
        {"PCB_BOTTOM_EDGE_KEEPOUT_MM": 3.0},
        "reaches past the bottom-side edge keepout",
    ),
    (
        validation.validate_large_part_gaps,
        {"PCB_POCKET_CLEARANCE_MM": 0.4},
        "would not take the board",
    ),
    (
        validation.validate_large_part_gaps,
        {"TILE_PLATE_GAP_PER_SIDE_MM": 0.5},
        "would not enter the case",
    ),
    (
        validation.validate_large_part_gaps,
        {"PCB_MOUNTING_HOLE_DIAMETER_MM": 3.4},
        "outside the play of its board hole",
    ),
)
_SCREWS: tuple[Fault, ...] = (
    (
        validation.validate_screws,
        {"CASE_INSERT_HOLE_DEPTH_MM": 5.0},
        "insert does not fit",
    ),
    (
        validation.validate_screws,
        {"PCB_SCREW_LENGTH_MM": 5.0},
        "board screw catches too little",
    ),
    (
        validation.validate_screws,
        {"PCB_SCREW_LENGTH_MM": 12.0},
        "board screw bottoms out",
    ),
    (
        validation.validate_screws,
        {"TILE_PLATE_SCREW_SEAT_MM": 5.1},
        "plate screw catches too little",
    ),
    (
        validation.validate_screws,
        {"CASE_HATCH_COVER_THICKNESS_MM": 5.1},
        "hatch screw catches too little",
    ),
    (
        validation.validate_screws,
        {"CASE_HATCH_COVER_THICKNESS_MM": 0.9},
        "hatch screw bottoms out",
    ),
    (
        validation.validate_screws,
        {"PLATE_SCREW_LENGTH_MM": 10.0},
        "plate screw bottoms out",
    ),
    (
        validation.validate_screws,
        {"TILE_PLATE_SCREW_HEAD_TOP_BELOW_SURFACE_MM": -0.1},
        "stands proud",
    ),
    (
        validation.validate_screws,
        {"TILE_PLATE_SCREW_SEAT_MM": 0.8, "PLATE_SCREW_LENGTH_MM": 7.0},
        "too thin under a screw head",
    ),
    (
        validation.validate_screws,
        {"RUBBER_FOOT_HEIGHT_MM": 3.0},
        "lower than the feet",
    ),
    (
        validation.validate_screws,
        {"TOUCHSCREEN_CIRCUIT_BOARD_FRONT_Z_MM": -5.1},
        "The screen screw catches too little thread",
    ),
    (
        validation.validate_screws,
        {"TILE_PLATE_SCREW_POSITIONS_MM": CONTRACT.plate_screws[:-1]},
        "12 plate screws",
    ),
    (
        validation.validate_screws,
        {"CASE_FOOT_POSITIONS_MM": CONTRACT.feet[:-1]},
        "14 feet",
    ),
    (
        validation.validate_screws,
        {"PCB_SUPPORT_POSITIONS_MM": (*CONTRACT.board_screws[:-1], (-120.0, -120.0))},
        "20 board screws",
    ),
)
_ROCKER: tuple[Fault, ...] = (
    (
        validation.validate_rocker,
        {"CASE_ROCKER_APERTURE_MM": (19.0, 13.0)},
        "cutout that every maker accepts",
    ),
    (
        validation.validate_rocker,
        {"CASE_ROCKER_PANEL_THICKNESS_MM": 3.0},
        "panel-thickness row",
    ),
    (
        validation.validate_rocker,
        {"CASE_ROCKER_POCKET_Z_MM": (4.0, 18.95)},
        "snap-in latches",
    ),
    (
        validation.validate_rocker,
        {"CASE_ROCKER_POCKET_Z_MM": (3.0, 18.75)},
        "snap-in latches",
    ),
    (
        validation.validate_rocker,
        {"CASE_ROCKER_POCKET_Z_MM": (2.5, 18.95)},
        "snap-in latches",
    ),
)
# Rule | changed value | just inside its limit | just outside. Worked out by hand from the
# other values, so a rule that halves the wrong thing or asks for less fails here.
_LIMITS: tuple[tuple[Callable[[], None], str, object, object], ...] = (
    (
        validation.validate_playing_area,
        "EXPANDER_OFFSET_MM",
        (0.0, -0.94),
        (0.0, -0.96),
    ),
    (
        validation.validate_playing_area,
        "TILE_PLATE_LED_POCKET_MM",
        (12.3, 12.3, 1.0),
        (12.5, 12.5, 1.0),
    ),
    (validation.validate_playing_area, "HALL_SENSOR_BODY_MM", (38.3, 2.0), (38.5, 2.0)),
    (
        validation.validate_plate,
        "LED_PACKAGE_MAX_SIZE_MM",
        (5.79, 5.1, 1.7),
        (5.81, 5.1, 1.7),
    ),
    (
        validation.validate_printable_minimums,
        "PCB_SUPPORT_BOSS_DIAMETER_MM",
        7.21,
        7.19,
    ),
    (validation.validate_printable_minimums, "SCREEN_POST_DIAMETER_MM", 7.21, 7.19),
    (
        validation.validate_printable_minimums,
        "TILE_PLATE_SCREEN_POCKETS_MM",
        ((Circle(0.0, 0.0, 5.0), 1.79),),
        ((Circle(0.0, 0.0, 5.0), 1.81),),
    ),
    (
        validation.validate_printable_minimums,
        "TILE_PLATE_SCREEN_POCKETS_MM",
        ((Rect(0.0, 4.0, 0.0, 10.1), 1.49),),
        ((Rect(0.0, 4.0, 0.0, 10.1), 1.51),),
    ),
    # A rib of up to 10 mm needs 1.2 mm, a longer one 1.5 mm.
    (
        validation.validate_printable_minimums,
        "TILE_PLATE_SCREEN_POCKETS_MM",
        ((Circle(0.0, 0.0, 4.0), 1.0), (Rect(5.21, 9.0, -20.0, 20.0), 1.0)),
        ((Circle(0.0, 0.0, 4.0), 1.0), (Rect(5.19, 9.0, -20.0, 20.0), 1.0)),
    ),
    (
        validation.validate_printable_minimums,
        "TILE_PLATE_SCREEN_POCKETS_MM",
        ((Rect(-49.2, -44.61, -218.7, -181.3), 1.4),),
        ((Rect(-49.2, -44.59, -218.7, -181.3), 1.4),),
    ),
    # Two hollows that share some space are one, and no rib stands between them.
    (
        validation.validate_printable_minimums,
        "TILE_PLATE_SCREEN_POCKETS_MM",
        ((Rect(-49.2, -43.09, -218.7, -181.3), 1.4),),
        ((Rect(-49.2, -43.11, -218.7, -181.3), 1.4),),
    ),
    (validation.validate_plate, "TILE_PLATE_LED_WINDOW_MM", (4.11, 4.11), (4.09, 4.09)),
    (validation.validate_plate, "TILE_PLATE_LED_WINDOW_MM", (4.59, 4.59), (4.61, 4.61)),
    (
        validation.validate_piece_seats,
        "PIECE_LOCATING_FOOT_INNER_SIDE_MM",
        14.99,
        15.01,
    ),
    (
        validation.validate_piece_seats,
        "PIECE_LOCATING_FOOT_INNER_SIDE_MM",
        14.41,
        14.39,
    ),
    (validation.validate_piece_seats, "PIECE_LOCATING_FOOT_SIDE_MM", 17.01, 16.99),
    (
        validation.validate_piece_seats,
        "LED_POSITION_MM",
        (12.91, 0.0),
        (12.89, 0.0),
    ),
    (validation.validate_large_part_gaps, "PCB_POCKET_CLEARANCE_MM", 0.502, 0.501),
    (validation.validate_large_part_gaps, "TILE_PLATE_GAP_PER_SIDE_MM", 0.84, 0.83),
    (validation.validate_large_part_gaps, "PCB_MOUNTING_HOLE_DIAMETER_MM", 3.87, 3.85),
    (validation.validate_screws, "PCB_SCREW_LENGTH_MM", 5.36, 5.34),
    (validation.validate_screws, "PCB_SCREW_LENGTH_MM", 9.34, 9.36),
    (validation.validate_rocker, "CASE_ROCKER_APERTURE_MM", (19.4, 12.9), (19.3, 12.9)),
    (validation.validate_rocker, "CASE_ROCKER_APERTURE_MM", (19.4, 12.9), (19.4, 12.8)),
    (validation.validate_rocker, "CASE_ROCKER_APERTURE_MM", (19.5, 13.0), (19.6, 13.0)),
    (validation.validate_rocker, "CASE_ROCKER_APERTURE_MM", (19.5, 13.0), (19.5, 13.1)),
)


class ValidationTest(unittest.TestCase):
    def test_the_contract_is_valid(self) -> None:
        validation.validate()

    def test_validate_runs_every_rule(self) -> None:
        rules = [name for name in vars(validation) if name.startswith("validate_")]
        self.assertEqual(len(rules), 10)
        for rule in rules:
            with (
                self.subTest(rule=rule),
                patch.object(validation, rule, side_effect=ValueError(rule)),
                self.assertRaisesRegex(ValueError, rule),
            ):
                validation.validate()

    def test_each_broken_value_is_refused(self) -> None:
        for check, values, message in (
            *_BOARD_FORMAT,
            *_PLAYING_AREA,
            *_PLATE,
            *_PIECE_SEATS,
            *_BOARD_IN_CASE,
            *_SCREWS,
            *_ROCKER,
        ):
            with (
                self.subTest(**values),
                patch.dict(vars(validation), values),
                self.assertRaisesRegex(ValueError, message),
            ):
                check()

    def test_each_limit_lies_where_the_numbers_put_it(self) -> None:
        for check, name, inside, outside in _LIMITS:
            with self.subTest(name=name, outside=outside):
                with patch.dict(vars(validation), {name: inside}):
                    check()
                with (
                    patch.dict(vars(validation), {name: outside}),
                    self.assertRaises(ValueError),
                ):
                    check()

    def test_a_collision_stops_the_import(self) -> None:
        """`validate()` runs the collision model, and for every Pi model."""
        seen: list[str] = []

        def record(model: PiModel) -> tuple[str, ...]:
            seen.append(model.name)
            return (
                ("boss (1, 2) to the Pi: 0.10 mm",)
                if len(seen) == len(PI_MODELS)
                else ()
            )

        with (
            patch.object(validation, "violations", record),
            self.assertRaisesRegex(ValueError, "With Raspberry Pi.*boss"),
        ):
            validation.validate()
        self.assertEqual(seen, [model.name for model in PI_MODELS])


class SummaryTest(unittest.TestCase):
    def test_the_summary_names_the_domain_and_the_main_sizes(self) -> None:
        summary = validation.describe("CAD")
        self.assertTrue(summary.startswith("CAD dimensions valid: "))
        self.assertIn("case 346 x 426 x 30 mm", summary)
        self.assertIn("board 320 x 400 mm", summary)
        self.assertIn("plate 339.6 x 419.6 mm", summary)


if __name__ == "__main__":
    unittest.main()
