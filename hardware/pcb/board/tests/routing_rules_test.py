"""The router must obey the same limits that KiCad's rule file gets."""

from dataclasses import replace
from unittest.mock import patch

from pcb.board.board import Board
from pcb.harness.base.pcbnew.design_rules import RuleArea

ROUTE = "pcb.harness.base.pcbnew.routing.run.route"


def test_the_router_gets_every_limit_of_the_design_rules() -> None:
    board = Board()
    area = RuleArea("Strip", (-10, -10, 10, 10), 0.2, 0.2, 0.6, 0.3)
    board.design_rules = replace(board.design_rules, areas=(area,))
    received: list[object] = []

    def record(*arguments: object) -> None:
        received.extend(arguments)

    with patch(ROUTE, record):
        board.route()
    assert received[2:] == [board.design_rules.routing, (area,)]
