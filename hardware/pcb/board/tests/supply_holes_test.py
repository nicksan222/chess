"""The current of a supply spreads over enough vias, so that none of them gets hot.

`copper_checks_test.py` holds the routed board to these limits; here two vias are taken away.
The warming is an estimate with a formula for tracks (IPC-2221). Nothing was measured.
"""

from dataclasses import replace
from pathlib import Path

import pytest

from pcb.board.board import Board
from pcb.board.copper_checks import SUPPLIES, copper_limits
from pcb.board.supply_holes import HoleLimit, hole_limits

from .copper_checks_test import TEST_CELL_MM, drop_limit, vias_at, without

# Three vias carry +5V down from the eFuse on its side away from the socket. The first one
# lies nearest to the pin.
OUTPUT_VIAS = ((-73.0, -218.05), (-71.9, -218.05), (-70.8, -218.05))


def test_the_holes_of_every_supply_are_judged(routed_board: Board) -> None:
    limits = copper_limits(routed_board)
    judged = {limit.net for limit in limits if isinstance(limit, HoleLimit)}
    assert judged == set(SUPPLIES)


def test_one_via_cannot_do_the_work_of_three(
    routed_board: Board, routed_file: Path
) -> None:
    """The lost voltage does not show it: that stays within its limit."""
    name = "+5V from the eFuse to the Pi"
    board = without(routed_file, lambda board: vias_at(board, OUTPUT_VIAS[1:]))
    drop = drop_limit(copper_limits(routed_board), name)
    replace(drop, cell_mm=TEST_CELL_MM).check(board)
    (holes,) = (limit for limit in hole_limits(routed_board) if limit.name == name)
    with pytest.raises(
        ValueError, match=r"the hole at \(-73.00, -178.05\) with 1\.\d+ A"
    ):
        holes.check(board)
