"""Silkscreen: the board's title, square names and the dotted square borders."""

from pcb.board.placement import board_point
from pcb.harness.base.pcbnew.layout import Label, Line
from pcb.harness.base.pcbnew.stackup import BoardIdentity
from shared import dimensions

IDENTITY = BoardIdentity("CHESS BOARD", "A", "2026-12-27")
SQUARE_NAME_OFFSET_MM = 12

DOT_PITCH_MM = 8
DOT_DIAMETER_MM = 0.6
# A dot is a very short line; the harness rejects a line without length.
DOT_LENGTH_MM = 0.02
SUPPORT_CLEARANCE_MM = 4


def labels() -> tuple[Label, ...]:
    return (Label(IDENTITY.legend(), board_point(116, -165), 1.5), *_square_names())


def _square_names() -> tuple[Label, ...]:
    return tuple(
        Label(
            square.name,
            board_point(
                square.centre_mm[0] - SQUARE_NAME_OFFSET_MM, square.centre_mm[1]
            ),
        )
        for square in dimensions.BOARD_SQUARES
    )


def grid_lines() -> tuple[Line, ...]:
    """Dot the borders between squares, except where a support screw head sits."""
    half = dimensions.PLAYING_SPAN_MM / 2
    borders = tuple(
        -half + index * dimensions.SQUARE_SIZE_MM
        for index in range(1, dimensions.GRID_COUNT)
    )
    steps = tuple(
        -half + index * DOT_PITCH_MM
        for index in range(1, round(dimensions.PLAYING_SPAN_MM / DOT_PITCH_MM))
    )
    dots = {(border, step) for border in borders for step in steps}
    dots.update((step, border) for border in borders for step in steps)
    return tuple(
        Line(
            board_point(x - DOT_LENGTH_MM / 2, y),
            board_point(x + DOT_LENGTH_MM / 2, y),
            DOT_DIAMETER_MM,
        )
        for x, y in sorted(dots)
        if _clears_supports(x, y)
    )


def _clears_supports(x_mm: float, y_mm: float) -> bool:
    return all(
        (x_mm - support_x) ** 2 + (y_mm - support_y) ** 2 >= SUPPORT_CLEARANCE_MM**2
        for support_x, support_y in dimensions.PCB_SUPPORT_POSITIONS_MM
    )
