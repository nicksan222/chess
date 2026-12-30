"""What is printed on the board can be read, on the right side and beside its part.

A text is taken as a box that is a little wider than KiCad's letters. KiCad itself checks
the drawn letters against pads and other text; it does not know what a part covers.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.layout import OUTLINE, screw_holes, spacer_holes
from pcb.board.markings import IDENTITY, labels, text_width_mm
from pcb.board.placement import board_point
from pcb.board.tests.reading import placed_parts, square_under
from pcb.harness import BoardComponent, PadKind, Point, Side
from pcb.harness.base.pcbnew.layout import Label
from shared.dimensions import BOARD_SQUARES
from shared.electronics.references import ComponentReference as Ref

BOARD = Board()
LABELS = labels()


@dataclass(frozen=True)
class Box:
    x0: float
    y0: float
    x1: float
    y1: float

    @classmethod
    def around(cls, centre: Point, width_mm: float, height_mm: float) -> Box:
        x, y = centre.x_mm, centre.y_mm
        return cls(
            x - width_mm / 2, y - height_mm / 2, x + width_mm / 2, y + height_mm / 2
        )

    def meets(self, other: Box) -> bool:
        return (
            self.x0 < other.x1
            and other.x0 < self.x1
            and self.y0 < other.y1
            and other.y0 < self.y1
        )


def text_box(label: Label) -> Box:
    size = text_width_mm(label.text, label.height_mm), label.height_mm
    return Box.around(label.center, *(size[::-1] if label.rotation_degrees else size))


def body_box(part: BoardComponent[StrEnum]) -> Box:
    courtyard = part.definition.courtyard
    size = courtyard.width_mm, courtyard.height_mm
    at = part.placement
    turned = at.rotation_degrees % 180 == 90
    return Box.around(Point(at.x_mm, at.y_mm), *(size[::-1] if turned else size))


def through_holes(part: BoardComponent[StrEnum]) -> tuple[Box, ...]:
    """The pads that reach the side on which the part does not stand."""
    land = part.definition.land_pattern
    pads = land.pads if land is not None else ()
    return tuple(
        Box.around(
            part.drawing_point(pad.center),
            pad.width_mm,
            pad.height_mm,
        )
        for pad in pads
        if pad.kind is PadKind.THROUGH_HOLE
    )


def hidden_or_cut(label: Label) -> set[str]:
    """What covers a text or cuts it."""
    text = text_box(label)
    found: set[str] = set()
    for part in placed_parts(BOARD):
        same_side = part.placement.side is label.side
        boxes = (body_box(part),) if same_side else through_holes(part)
        if any(text.meets(box) for box in boxes):
            found.add(part.reference)
    for hole in (*screw_holes(), *spacer_holes()):
        # The washer or spacer covers its keep-out area.
        size = hole.keepout_diameter_mm or hole.diameter_mm
        if text.meets(Box.around(hole.center, size, size)):
            found.add(hole.reference)
    for cutout in OUTLINE.cutouts:
        if text.meets(Box.around(cutout.center, cutout.width_mm, cutout.height_mm)):
            found.add("opening")
    half_width, half_height = OUTLINE.width_mm / 2 - 0.5, OUTLINE.height_mm / 2 - 0.5
    if max(-text.x0, text.x1) > half_width or max(-text.y0, text.y1) > half_height:
        found.add("edge")
    return found


def test_no_text_is_covered_or_cut() -> None:
    bad = {label.text: found for label in LABELS if (found := hidden_or_cut(label))}
    assert not bad


@pytest.mark.parametrize(
    ("place", "obstacle"),
    [
        ((110, -165), "H20"),  # Under a screw's washer.
        ((-20, -172), "opening"),
        ((-155, -100), "edge"),
        ((-104, -172), "U76"),
        ((-88, -212), "C1"),  # The leads of a capacitor on the other side.
    ],
)
def test_a_text_in_a_bad_place_is_found(
    place: tuple[float, float], obstacle: str
) -> None:
    title = replace(LABELS[0], center=board_point(*place))
    assert obstacle in hidden_or_cut(title)


def printed_texts(board: pcbnew.BOARD) -> list[pcbnew.PCB_TEXT]:
    """The texts of the board and the names of its parts, as KiCad draws them."""
    names = (footprint.Reference() for footprint in board.GetFootprints())
    texts = (item for item in board.GetDrawings() if isinstance(item, pcbnew.PCB_TEXT))
    silk = (pcbnew.F_SilkS, pcbnew.B_SilkS)
    return [
        text
        for text in (*names, *texts)
        if text.IsVisible() and text.GetLayer() in silk
    ]


def texts_over_holes(board: pcbnew.BOARD) -> set[str]:
    """A letter over a hole breaks, also over that of a covered via."""
    pads = (pad for footprint in board.GetFootprints() for pad in footprint.Pads())
    vias = (item for item in board.GetTracks() if isinstance(item, pcbnew.PCB_VIA))
    drilled = (*(pad for pad in pads if pad.HasHole()), *vias)
    holes = [item.GetEffectiveHoleShape() for item in drilled]
    return {
        text.GetText()
        for text in printed_texts(board)
        if any(text.GetEffectiveShape().Collide(hole, 0) for hole in holes)
    }


def test_no_text_or_name_is_printed_over_a_hole(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    texts = {text.GetText() for text in printed_texts(board)}
    assert {"J6", "U80", *(label.text for label in LABELS)} <= texts
    assert not texts_over_holes(board)


def test_a_name_over_a_via_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    via = next(item for item in board.GetTracks() if isinstance(item, pcbnew.PCB_VIA))
    (name,) = (text for text in printed_texts(board) if text.GetText() == "J6")
    name.SetPosition(via.GetPosition())
    assert "J6" in texts_over_holes(board)


def misread_texts(board: pcbnew.BOARD) -> set[str]:
    """Texts upside down or in mirror writing for someone who looks at their side."""
    return {
        text.GetText()
        for text in printed_texts(board)
        if round(text.GetDrawRotation().AsDegrees()) not in {0, 90}
        or text.IsMirrored() != (text.GetLayer() == pcbnew.B_SilkS)
    }


def test_every_text_and_name_is_the_right_way_round(routed_file: Path) -> None:
    assert not misread_texts(pcbnew.LoadBoard(str(routed_file)))


def test_a_turned_or_mirrored_text_is_found(routed_file: Path) -> None:
    board = pcbnew.LoadBoard(str(routed_file))
    texts = {text.GetText(): text for text in printed_texts(board)}
    texts["SCREEN"].Rotate(texts["SCREEN"].GetPosition(), pcbnew.EDA_ANGLE(180))
    texts["U80"].SetMirrored(True)
    texts["ROCKER SWITCH"].SetMirrored(False)
    assert misread_texts(board) == {"SCREEN", "U80", "ROCKER SWITCH"}


def test_no_two_texts_overlap() -> None:
    boxes = [(label.side, label.text, text_box(label)) for label in LABELS]
    pairs = {
        (text, other_text)
        for index, (side, text, box) in enumerate(boxes)
        for other_side, other_text, other in boxes[index + 1 :]
        if side is other_side and box.meets(other)
    }
    assert not pairs


def test_every_text_is_large_enough_to_print_and_read() -> None:
    assert min(label.height_mm for label in LABELS) >= 1.0
    assert min(label.width_mm for label in LABELS) >= 0.15


def test_the_board_names_itself_and_every_square_once() -> None:
    texts = [label.text for label in LABELS if label.side is Side.TOP]
    assert texts.count(IDENTITY.legend()) == 1
    assert all(texts.count(square.name) == 1 for square in BOARD_SQUARES)


def test_every_square_name_stands_on_its_own_square() -> None:
    names = {square.name for square in BOARD_SQUARES}
    printed = [label for label in LABELS if label.text in names]
    assert {label.text: square_under(label.center) for label in printed} == {
        name: name for name in names
    }


def nearest_part(label: Label) -> str:
    """The part on the side of a text that is closest to it.

    The holes for the console have their names on both sides.
    """
    parts = [
        part
        for part in placed_parts(BOARD)
        if part.placement.side is label.side or part.reference == Ref.UART_PADS
    ]

    def distance(part: BoardComponent[StrEnum]) -> float:
        body, at = body_box(part), label.center
        dx = max(body.x0 - at.x_mm, 0, at.x_mm - body.x1)
        dy = max(body.y0 - at.y_mm, 0, at.y_mm - body.y1)
        return dx**2 + dy**2

    return min(parts, key=distance).reference


@pytest.mark.parametrize(
    ("text", "side", "reference"),
    [
        ("USB-C 5 V", Side.BOTTOM, "J6"),
        ("ROCKER SWITCH", Side.BOTTOM, "J7"),
        ("SCREEN", Side.BOTTOM, "J5"),
        ("VCC 5V", Side.BOTTOM, "J5"),
        ("PIN 1", Side.BOTTOM, "J1"),
        ("PI CONSOLE 3.3 V", Side.TOP, "J8"),
        ("GATE", Side.TOP, "TP17"),
        ("LED_5V", Side.TOP, "TP14"),
        ("VBUS", Side.TOP, "TP13"),
    ],
)
def test_a_legend_stands_beside_its_part(text: str, side: Side, reference: str) -> None:
    (label,) = (each for each in LABELS if each.text == text and each.side is side)
    assert nearest_part(label) == reference


# The words beside the pins of the module: LCDWIKI MSP3526, schematic of 2023-03-27, P2.
RIBBON = """
VCC GND LCD_CS LCD_RST LCD_RS SDI SCK LED SDO CTP_SCL CTP_RST CTP_SDA CTP_INT SD_CS
"""


@pytest.mark.parametrize(
    ("connector", "text", "pin"),
    [
        ("J1", "PIN 1", "1"),
        *(("J5", text, str(pin)) for pin, text in enumerate(RIBBON.split(), start=1)),
    ],
)
def test_a_pin_is_named_at_its_own_end(connector: str, text: str, pin: str) -> None:
    (part,) = (each for each in placed_parts(BOARD) if each.reference == connector)
    # The supply also says how much it is.
    texts = {"VCC": "VCC 5V"}.get(text, text)
    (label,) = (
        each
        for each in LABELS
        if each.text == texts and nearest_part(each) == connector
    )
    land = part.definition.land_pattern
    assert land is not None
    places = {str(pad.pin): part.drawing_point(pad.center) for pad in land.pads}

    def distance(name: str) -> float:
        at = places[name]
        dx, dy = at.x_mm - label.center.x_mm, at.y_mm - label.center.y_mm
        return dx**2 + dy**2

    assert min(places, key=distance) == pin
