"""The routed board, made once for all tests that look at its copper."""

from pathlib import Path

import pytest

from pcb.board.board import Board
from pcb.board.tests.golden import write_routed


@pytest.fixture(scope="session")
def routed_board() -> Board:
    board = Board()
    board.route()
    return board


@pytest.fixture(scope="session")
def routed_file(routed_board: Board, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Its KiCad file with filled planes. Tests change copies in memory, not the file."""
    return write_routed(routed_board, tmp_path_factory.mktemp("routed") / "board")
