"""The list of published pictures names bundles that exist and covers the whole product."""

import unittest

from cad.board.assembly_order import assembly_steps
from cad.board.board import Board
from cad.board.tests.stand_in_board import stand_in_snapshot
from cad.board.views import FINISHED, VIEWS, shown


class ViewListTest(unittest.TestCase):
    def test_every_name_belongs_to_the_assembly(self) -> None:
        bundles = {"case", *(step.bundle.name for step in assembly_steps())}
        self.assertEqual(shown(FINISHED), bundles)
        for view in VIEWS:
            with self.subTest(view=view.name):
                self.assertLessEqual(shown(view), bundles)
                self.assertLessEqual(set(view.lifts), bundles)

    def test_the_owner_sees_the_board_from_all_sides_and_each_printed_part(
        self,
    ) -> None:
        names = {view.name for view in VIEWS}
        self.assertEqual(len(names), len(VIEWS))
        self.assertLessEqual(
            {
                "board-assembly-finished",
                "board-assembly-open",
                "board-assembly-below",
                *(
                    part.output_name
                    for part in Board(stand_in_snapshot()).printable_components()
                ),
            },
            names,
        )
        for view in VIEWS:
            self.assertGreaterEqual(min(view.size_px), 1200)


if __name__ == "__main__":
    unittest.main()
