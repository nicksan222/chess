"""The order of assembly moves every part of the board once and ends in one piece."""

import unittest
from collections.abc import Sequence

from cad.board.assembly_order import assembly_steps, bundle_of, card_way, moves
from cad.board.board import Board
from cad.board.tests.stand_in_board import stand_in_snapshot
from shared import dimensions as d

# The assembly order of the data sheet, by the numbers it has there.
DATA_SHEET = (
    ("feet", "rocker", "diffusers"),
    ("ribbon", "Pi spacers", "upper Pi screws", "Pi", "lower Pi screws"),
    ("rocker lead", "circuit board", "board screws"),
    ("screen", "screen screws"),
    ("plate", "plate screws"),
    ("memory card", "hatch cover", "hatch screws", "power plug"),
)


def too_early(names: Sequence[str]) -> list[str]:
    """Steps that come before one with a lower number in the data sheet."""
    number = {name: index for index, group in enumerate(DATA_SHEET) for name in group}
    return [
        name
        for index, name in enumerate(names)
        if any(number[later] < number[name] for later in names[index:])
    ]


class AssemblyOrderTest(unittest.TestCase):
    def test_every_part_belongs_to_a_bundle_that_is_moved(self) -> None:
        board = Board(stand_in_snapshot())
        parts = {name for part in board.components() for name in part.object_names}
        moved = {step.bundle.name for step in assembly_steps()}
        self.assertEqual({bundle_of(name) for name in parts}, moved | {"case"})

    def test_the_longest_name_decides_between_two_bundles(self) -> None:
        for name, bundle in (
            ("Proxy_Host_Board_card", "memory card"),
            ("Proxy_Host_Board_Header", "Pi"),
            ("POWER_SWITCH_Lead_Reserve", "rocker lead"),
            ("POWER_SWITCH_Body", "rocker"),
            ("PCB_J1_Body", "circuit board"),
            ("Proxy_Display_Ribbon", "ribbon"),
            ("Proxy_Display_Ribbon_Plug_At_Board", "ribbon"),
            ("Proxy_Display_Ribbon_Plug_At_Screen", "screen"),
        ):
            with self.subTest(name=name):
                self.assertEqual(bundle_of(name), bundle)

    def test_an_unknown_part_is_refused(self) -> None:
        with self.assertRaisesRegex(ValueError, "Forgotten_Part"):
            bundle_of("Forgotten_Part")

    def test_everything_ends_in_the_case(self) -> None:
        *_, last = moves(assembly_steps())
        self.assertEqual(
            last.moving | last.standing,
            {"case", *(step.bundle.name for step in assembly_steps())},
        )

    def test_the_board_comes_down_with_the_pi_and_without_the_card(self) -> None:
        by_name = {move.step.bundle.name: move for move in moves(assembly_steps())}
        board = by_name["circuit board"]
        self.assertLessEqual({"Pi", "Pi spacers", "ribbon"}, board.moving)
        self.assertNotIn("memory card", board.moving | board.standing)
        self.assertLessEqual({"case", "rocker", "rocker lead"}, board.standing)

    def test_the_steps_follow_the_data_sheet(self) -> None:
        """The ways do not show it: the screen would also pass through a seated plate."""
        names = [step.bundle.name for step in assembly_steps()]
        self.assertEqual(
            sorted(names), sorted(name for group in DATA_SHEET for name in group)
        )
        self.assertEqual(too_early(names), [])
        names.remove("plate")
        names.insert(names.index("screen"), "plate")
        self.assertEqual(too_early(names), ["plate"])

    def test_the_card_is_the_last_part_before_its_cover(self) -> None:
        names = [step.bundle.name for step in assembly_steps()]
        self.assertEqual(
            names[names.index("memory card") + 1 :],
            ["hatch cover", "hatch screws", "power plug"],
        )

    def test_the_pocket_is_as_long_as_the_card_is_deep(self) -> None:
        """The card must leave the Pi before it can go down through the hatch."""
        for model in d.PI_MODELS:
            with self.subTest(model=model.name):
                card = d.pi_on_board_rect(model.card, model)
                board = d.pi_on_board_rect(model.board_box, model)
                room = d.CASE_HATCH_OPENING_MM.x1 - card.x1
                self.assertGreaterEqual(room, board.x1 - card.x0)
                (out, _, _), _ = card_way(model)
                self.assertLess(out, room)


if __name__ == "__main__":
    unittest.main()
