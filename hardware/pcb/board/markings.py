"""Silkscreen: title, square names and borders, connector legends, names of test pads.

Parts bring their own reference, pin one and polarity. The legends here say what a plug or
a pad is for, in words that do not need the schematic.
"""

from dataclasses import dataclass

from pcb.board.nets import BoardNet
from pcb.board.placement import board_point
from pcb.board.probe_pads import PROBED_NETS
from pcb.harness import Side
from pcb.harness.base.pcbnew.layout import Label, Line
from pcb.harness.base.pcbnew.stackup import BoardIdentity
from shared import dimensions
from shared.dimensions.strip import (
    DISPLAY_CONNECTOR_HOLES_ON_BOARD_X_MM,
    display_pin_y,
)
from shared.electronics.display_connector import DisplayConnectorPin
from shared.electronics.references import ComponentReference as Ref

IDENTITY = BoardIdentity("CHESS BOARD", "A", "2026-12-31")
SQUARE_NAME_OFFSET_MM = 12
# For the people who solder: D1 is a square of the board and a diode too.
PRINT_NOTE = "A1 to H8 beside the sensors are names of chess squares, not of parts."

DOT_PITCH_MM = 8
DOT_DIAMETER_MM = 0.6
# A dot is a very short line; the harness rejects a line without length.
DOT_LENGTH_MM = 0.02
SUPPORT_CLEARANCE_MM = 4


# Small text names one pad, large text a connector.
SMALL_MM, LARGE_MM = 1.0, 1.5
# A thin stroke keeps small letters open; PCBWay prints 0.15 mm and more.
STROKE_MM = {SMALL_MM: 0.15, LARGE_MM: 0.2}
# In the free strip between the last row of squares and the screen opening.
TITLE_AT_MM = (0.0, -166.0)


@dataclass(frozen=True)
class Legend:
    """Text beside a part of the strip, ``dx_mm`` and ``dy_mm`` from the part's middle."""

    part: Ref
    text: str
    dx_mm: float
    dy_mm: float
    side: Side = Side.BOTTOM
    height_mm: float = LARGE_MM


# The connectors stand on the underside. The console pads are holes, open on both sides.
LEGENDS = (
    Legend(Ref.POWER_INPUT, "USB-C 5 V", -16.0, 1.6),
    Legend(Ref.ROCKER_HEADER, "ROCKER SWITCH", 0.0, -6.0),
    Legend(Ref.DISPLAY_CONNECTOR, "SCREEN", 1.7, 21.5),
    Legend(Ref.HOST_GPIO_HEADER, "RASPBERRY PI", 0.0, 37.0),
    Legend(Ref.HOST_GPIO_HEADER, "PIN 1", 24.1, 4.6, height_mm=SMALL_MM),
    *(
        legend
        for side in Side
        for legend in (
            # Moved left, so that it stands nearer to J8 than to the resistor beside it.
            Legend(Ref.UART_PADS, "PI CONSOLE 3.3 V", -1.5, 4.4, side),
            Legend(Ref.UART_PADS, "GND", -2.7, -2.2, side, SMALL_MM),
            Legend(Ref.UART_PADS, "TX", 0.0, -2.2, side, SMALL_MM),
            Legend(Ref.UART_PADS, "RX", 2.54, -2.2, side, SMALL_MM),
        )
    ),
)

# The words that the module has beside its own pins, so that both ends of the ribbon can be
# compared (LCDWIKI MSP3526). Only the supply says more: the module takes 5 V.
RIBBON_NAMES = {
    DisplayConnectorPin.FIVE_VOLTS: "VCC 5V",
    DisplayConnectorPin.GROUND: "GND",
    DisplayConnectorPin.DISPLAY_SELECT_N: "LCD_CS",
    DisplayConnectorPin.DISPLAY_RESET_N: "LCD_RST",
    DisplayConnectorPin.DATA_OR_COMMAND: "LCD_RS",
    DisplayConnectorPin.DATA_TO_DISPLAY: "SDI",
    DisplayConnectorPin.CLOCK: "SCK",
    DisplayConnectorPin.BACKLIGHT: "LED",
    DisplayConnectorPin.DATA_FROM_DISPLAY: "SDO",
    DisplayConnectorPin.TOUCH_CLOCK: "CTP_SCL",
    DisplayConnectorPin.TOUCH_RESET_N: "CTP_RST",
    DisplayConnectorPin.TOUCH_DATA: "CTP_SDA",
    DisplayConnectorPin.TOUCH_INTERRUPT_N: "CTP_INT",
    DisplayConnectorPin.CARD_SELECT_N: "SD_CS",
}
# From the middle of a pin to its name, behind the land and the outline of the housing.
RIBBON_NAME_GAP_MM = 1.4

# Shorter than the net where the name would not fit beside its pad.
PAD_NAMES = {
    BoardNet.ROCKER_SUPPLY: "ROCKER IN",
    BoardNet.ROCKER_ON: "ROCKER ON",
    BoardNet.SWITCH_GATE: "GATE",
}
# The pads of the front row are too close for text side by side: theirs is upright.
PAD_NAME_GAP_MM = 1.6
FRONT_ROW_Y_MM = min(y for _, y in dimensions.TEST_PAD_POSITIONS_MM)


def labels() -> tuple[Label, ...]:
    title = _label(IDENTITY.legend(), TITLE_AT_MM, LARGE_MM)
    return (title, *_square_names(), *_legends(), *_ribbon_names(), *_pad_names())


def text_width_mm(text: str, height_mm: float) -> float:
    """How far KiCad's own font reaches, slightly rounded up."""
    return 0.95 * height_mm * len(text)


def _label(
    text: str,
    at: tuple[float, float],
    height_mm: float,
    side: Side = Side.TOP,
    rotation_degrees: float = 0.0,
) -> Label:
    stroke = STROKE_MM[height_mm]
    return Label(text, board_point(*at), height_mm, stroke, side, rotation_degrees)


def _legends() -> tuple[Label, ...]:
    return tuple(
        _label(
            legend.text,
            (place.x_mm + legend.dx_mm, place.y_mm + legend.dy_mm),
            legend.height_mm,
            legend.side,
        )
        for legend in LEGENDS
        for place in (dimensions.STRIP_PLACEMENTS[legend.part],)
    )


def _ribbon_names() -> tuple[Label, ...]:
    """The name of each pin of the ribbon, on the side from which it is plugged."""
    return tuple(
        _label(
            text,
            (
                DISPLAY_CONNECTOR_HOLES_ON_BOARD_X_MM
                + RIBBON_NAME_GAP_MM
                + text_width_mm(text, SMALL_MM) / 2,
                display_pin_y(pin),
            ),
            SMALL_MM,
            Side.BOTTOM,
        )
        for pin, text in RIBBON_NAMES.items()
    )


def _pad_names() -> tuple[Label, ...]:
    """The net of each test pad, in front of the front row and on the right elsewhere."""
    names: list[Label] = []
    for net, (x, y) in zip(PROBED_NETS, dimensions.TEST_PAD_POSITIONS_MM, strict=True):
        text = PAD_NAMES.get(net, net.label)
        away = PAD_NAME_GAP_MM + text_width_mm(text, SMALL_MM) / 2
        if y == FRONT_ROW_Y_MM:
            names.append(_label(text, (x, y - away), SMALL_MM, rotation_degrees=90))
        else:
            # The pad's via stands between the pad and its name.
            names.append(_label(text, (x + away + 0.6, y), SMALL_MM))
    return tuple(names)


def _square_names() -> tuple[Label, ...]:
    return tuple(
        _label(
            square.name,
            (square.centre_mm[0] - SQUARE_NAME_OFFSET_MM, square.centre_mm[1]),
            LARGE_MM,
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
