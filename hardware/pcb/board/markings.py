"""Silkscreen: connector notes, square names and the dotted square borders."""

from pcb.board.controls import button_labels
from pcb.board.placement import board_point
from pcb.harness.base.pcbnew.layout import Label, Line
from shared import dimensions

NOTE_HEIGHT_MM = 0.8
SQUARE_NAME_OFFSET_MM = 12

DOT_PITCH_MM = 8
DOT_DIAMETER_MM = 0.6
# A dot is a very short line; the harness rejects a line without length.
DOT_LENGTH_MM = 0.02
SUPPORT_CLEARANCE_MM = 4


def labels() -> tuple[Label, ...]:
    return (*_board_notes(), *_part_notes(), *_square_names(), *button_labels())


def _board_notes() -> tuple[Label, ...]:
    return (
        Label("CHESS BOARD", board_point(116, -165), 1.5),
        Label(
            "J4: 1 DC-IN 2 GND 3 FUSED 4 RUN", board_point(-105, 125.9), NOTE_HEIGHT_MM
        ),
        Label("U5 SPI 3V3 -> LED 5V", board_point(-60, -165), NOTE_HEIGHT_MM),
        Label("LED DATA + CLK IN", board_point(-127, -118), NOTE_HEIGHT_MM),
    )


def _part_notes() -> tuple[Label, ...]:
    """Notes that follow their part's position in the shared strip table."""
    notes: list[Label] = []
    for reference, text, up in (
        ("F1", "F1 2A FAST", -3.4),
        ("D1", "D1 TVS", 2.6),
        ("J2", "J2 OLED: 1 GND 2 3V3 3 SCL 4 SDA", 4.1),
    ):
        x, y = dimensions.PCB_STRIP_PLACEMENTS[reference].centre_mm
        notes.append(Label(text, board_point(x, y + up), NOTE_HEIGHT_MM))
    return tuple(notes)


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
