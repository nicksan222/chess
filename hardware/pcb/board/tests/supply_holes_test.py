"""The current of a supply spreads over enough vias, so that none of them gets hot.

`copper_checks_test.py` holds the routed board to these limits; here six vias are taken away.
The warming is an estimate with a formula for tracks (IPC-2221). Nothing was measured.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from pcb.board.board import Board
from pcb.board.copper_checks import SUPPLIES, copper_limits
from pcb.board.supply_holes import HoleLimit, hole_limits
from pcb.board.wiring.power_entry import FIVE_VOLT_VIAS

from .copper_checks_test import TEST_CELL_MM, drop_limit, vias_at, without


def test_the_holes_of_every_supply_are_judged(routed_board: Board) -> None:
    limits = copper_limits(routed_board)
    judged = {limit.net for limit in limits if isinstance(limit, HoleLimit)}
    assert judged == set(SUPPLIES)


def test_two_vias_cannot_do_the_work_of_eight(
    routed_board: Board, routed_file: Path
) -> None:
    """The lost voltage does not show it: that stays within its limit."""
    name = "+5V from the input switch to the Pi"
    assert len(FIVE_VOLT_VIAS) == 8
    board = without(routed_file, lambda board: vias_at(board, FIVE_VOLT_VIAS[1:-1]))
    drop = drop_limit(copper_limits(routed_board), name)
    replace(drop, cell_mm=TEST_CELL_MM).check(board)
    (holes,) = (limit for limit in hole_limits(routed_board) if limit.name == name)
    with pytest.raises(
        ValueError, match=r"the hole at \(-\d\d\.\d0, -174\.20\) with 1\.\d+ A"
    ):
        holes.check(board)
