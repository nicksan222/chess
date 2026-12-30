"""Every printed net name stands at a pad that carries this net.

Whoever holds a probe or a serial adapter against the board goes by these words. The texts
are read as KiCad draws them on the finished board, each against the pads of its own face.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from operator import itemgetter
from pathlib import Path

import pcbnew
import pytest

from pcb.board.board import Board
from pcb.board.markings import IDENTITY
from pcb.board.tests.reading import placed_parts
from pcb.harness import Side
from shared.dimensions import BOARD_SQUARES

# What a word promises. The names of the pads are those of docs/bring-up.md, "Test pads";
# TX is what the Pi sends. PIN 1 marks that of the Pi, which is 3.3 V. The words at the ribbon
# are those that the module has beside its own pins.
PROMISED_NETS = {
    "+3V3": "+3V3",
    "GND": "GND",
    "+5V": "+5V",
    "VBUS": "VBUS",
    "LED_5V": "LED_5V",
    "ROCKER ON": "ROCKER_ON",
    "ROCKER IN": "ROCKER_SUPPLY",
    "GATE": "SWITCH_GATE",
    "TX": "UART_TX",
    "RX": "UART_RX_R",
    "PIN 1": "+3V3",
    "VCC 5V": "SCREEN_5V",
    "LCD_CS": "LCD_CS_N_CABLE",
    "LCD_RST": "LCD_RST_N_CABLE",
    "LCD_RS": "LCD_DC_CABLE",
    "SDI": "LCD_MOSI_CABLE",
    "SCK": "LCD_SCLK_CABLE",
    "LED": "LCD_BL_PWM_CABLE",
    "SDO": "LCD_MISO_CABLE",
    "CTP_SCL": "TOUCH_SCL_5V",
    "CTP_RST": "TOUCH_RST_N_CABLE",
    "CTP_SDA": "TOUCH_SDA_5V",
    "CTP_INT": "TOUCH_INT_N_CABLE",
    "SD_CS": "",
}
# Titles, which name a whole connector or the board.
TITLES = {
    IDENTITY.legend(),
    "PI CONSOLE 3.3 V",
    "RASPBERRY PI",
    "ROCKER SWITCH",
    "SCREEN",
    "USB-C 5 V",
}
# The first contact of the Pi, and every pin of the ribbon, whose plugs have no key.
NAMED_CONTACTS = {
    (Side.BOTTOM, "J1.1"),
    *((Side.BOTTOM, f"J5.{pin}") for pin in range(1, 15)),
}
# Chosen: the closest test pads are 4 mm apart, so a word further off belongs to none.
BESIDE_MM = 4.0
FACES = {
    pcbnew.F_SilkS: (Side.TOP, pcbnew.F_Cu),
    pcbnew.B_SilkS: (Side.BOTTOM, pcbnew.B_Cu),
}


@dataclass(frozen=True)
class PrintedName:
    """A word on the board and the pad that lies closest to its letters."""

    word: str
    side: Side
    pad: str
    net: str
    gap_mm: float

    def broken_promise(self) -> str | None:
        """What is wrong for someone who goes by the word, if anything."""
        if self.net != PROMISED_NETS[self.word]:
            return f"{self.word} stands at {self.pad}, which is {self.net or 'open'}"
        if self.gap_mm > BESIDE_MM:
            return f"{self.word} stands {self.gap_mm:.1f} mm from {self.pad}"
        return None


def board_texts(board: pcbnew.BOARD) -> list[pcbnew.PCB_TEXT]:
    """The texts of the board itself, without the references of its parts."""
    return [item for item in board.GetDrawings() if isinstance(item, pcbnew.PCB_TEXT)]


def pads_with_copper(board: pcbnew.BOARD) -> list[pcbnew.PAD]:
    return [
        pad
        for part in board.GetFootprints()
        for pad in part.Pads()
        if pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH
    ]


def name_of(pad: pcbnew.PAD) -> str:
    return f"{pad.GetParentFootprint().GetReference()}.{pad.GetNumber()}"


def printed_names(board: pcbnew.BOARD) -> Iterator[PrintedName]:
    pads = pads_with_copper(board)
    for text in board_texts(board):
        if text.GetText() not in PROMISED_NETS:
            continue
        side, copper = FACES[text.GetLayer()]
        letters = text.GetEffectiveShape()
        gap, nearest = min(
            (
                (letters.GetClearance(pad.GetEffectiveShape(copper)), pad)
                for pad in pads
                if pad.IsOnLayer(copper)
            ),
            key=itemgetter(0),
        )
        yield PrintedName(
            text.GetText(),
            side,
            name_of(nearest),
            nearest.GetNetname(),
            pcbnew.ToMM(gap),
        )


def broken_promises(board: pcbnew.BOARD) -> set[str]:
    return {fault for name in printed_names(board) if (fault := name.broken_promise())}


@pytest.fixture
def board(routed_file: Path) -> pcbnew.BOARD:
    """A copy in memory that a test may change."""
    return pcbnew.LoadBoard(str(routed_file))


def test_every_name_stands_at_its_net(board: pcbnew.BOARD) -> None:
    assert not broken_promises(board)


def test_every_pad_for_a_probe_or_a_plug_has_one_name(board: pcbnew.BOARD) -> None:
    bare_parts = {
        part.reference for part in placed_parts(Board()) if part.definition.bare_copper
    }
    bare_pads = {
        (side, name_of(pad))
        for pad in pads_with_copper(board)
        for side, copper in FACES.values()
        if pad.GetParentFootprint().GetReference() in bare_parts
        and pad.IsOnLayer(copper)
    }
    # Twelve test pads, and three console holes that are open on both faces.
    assert len(bare_pads) == 12 + 3 * 2
    names = [(name.side, name.pad) for name in printed_names(board)]
    assert sorted(names) == sorted(bare_pads | NAMED_CONTACTS)


def test_every_other_text_is_a_title_or_a_square(board: pcbnew.BOARD) -> None:
    """A new word belongs in one of the tables above."""
    others = {text.GetText() for text in board_texts(board)} - PROMISED_NETS.keys()
    assert others == TITLES | {square.name for square in BOARD_SQUARES}


def test_exchanged_names_are_found(board: pcbnew.BOARD) -> None:
    exchanged = {"TX": "RX", "RX": "TX", "VBUS": "ROCKER IN", "ROCKER IN": "VBUS"}
    for text in board_texts(board):
        if text.GetLayer() == pcbnew.F_SilkS and text.GetText() in exchanged:
            text.SetText(exchanged[text.GetText()])
    assert broken_promises(board) == {
        "RX stands at J8.2, which is UART_TX",
        "TX stands at J8.3, which is UART_RX_R",
        "ROCKER IN stands at TP13.1, which is VBUS",
        "VBUS stands at TP12.1, which is ROCKER_SUPPLY",
    }


def test_a_name_that_moved_is_found(board: pcbnew.BOARD) -> None:
    texts = {text.GetText(): text for text in board_texts(board)}
    texts["ROCKER ON"].SetPosition(texts["ROCKER IN"].GetPosition())
    place = texts["LCD_CS"].GetPosition()
    texts["LCD_CS"].SetPosition(pcbnew.VECTOR2I(place.x, place.y + pcbnew.FromMM(2.54)))
    assert broken_promises(board) == {
        "ROCKER ON stands at TP12.1, which is ROCKER_SUPPLY",
        "LCD_CS stands at J5.4, which is LCD_RST_N_CABLE",
    }


def test_a_pad_on_another_net_than_its_name_is_found(board: pcbnew.BOARD) -> None:
    pad = board.FindFootprintByReference("TP17")
    supply = board.FindNet("+5V")
    assert pad is not None and supply is not None
    for copper in pad.Pads():
        copper.SetNet(supply)
    assert broken_promises(board) == {"GATE stands at TP17.1, which is +5V"}
