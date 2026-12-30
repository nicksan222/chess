"""What the files for the board maker and the assembler must show, written down by hand.

`pcb.harness.checks.fabrication` reads the finished files and compares them with this and
with the declared pins. That proves what the files say, not what a factory makes of them.
"""

from pathlib import Path

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.shop_limits import (
    EDGE,
    HOLE_TO_COPPER,
    MASK_BRIDGE,
    MASK_OPENING,
    NARROWEST_TRACK_MM,
    OUTSIDE_GAP,
)
from pcb.harness.checks.fabrication.comparison import Comparison, compare
from pcb.harness.checks.fabrication.facts import BoardFacts, FileLimits
from pcb.harness.checks.fabrication.holes import HoleSize
from shared.electronics.references import ComponentReference as Ref

# Copper of a plane in mm2: at least nine tenths of its part of the board. The board is
# 320 x 400 mm with openings of 102 x 60 mm and 25 x 55 mm; its first 320 mm are squares.
_OPENINGS_MM2 = 102 * 60 + 25 * 55
_WHOLE_LAYER_MM2 = 0.9 * (320 * 400 - _OPENINGS_MM2)
_SQUARES_MM2 = 0.9 * 320 * 320
_STRIP_MM2 = 0.9 * (320 * 80 - _OPENINGS_MM2)
# Round the openings to the Pi: 232 x 16 mm and 31 x 40 mm.
_WAY_TO_THE_PI_MM2 = 0.9 * (232 * 16 + 31 * 40)
# A pour between parts covers what their pads leave of it. `copper_checks.py` judges whether
# that carries the current, so here it only has to be there.
_POUR_MM2 = 10.0

_GROUND = {BoardNet.GROUND.label: (_WHOLE_LAYER_MM2,)}

_SMALLEST_MM = FileLimits(
    # A narrower joint may not survive the etching.
    joint_mm=NARROWEST_TRACK_MM,
    # The files must keep what KiCad checked on the board.
    gap_mm=OUTSIDE_GAP.board_mm,
    hole_gap_mm=HOLE_TO_COPPER.board_mm,
    edge_gap_mm=EDGE.board_mm,
    mask_bridge_mm=MASK_BRIDGE.regular_mm,
    # Assumed, because no page of the shop says how far a mask may lie beside its place: as
    # much as the largest opening of this board reaches past its pad.
    opening_gap_mm=MASK_OPENING.board_mm,
)

# Parts whose contacts would short with solder if the shop left out the mask between them.
_FINE_CONTACTS = (
    "J6 (TYPE-C-31-M-12)",
    *(f"U{number} (TCA9554PWR)" for number in (1, 2, 3, 4, 70, 71, 72, 73)),
)
_NOTE_LINES = (
    # The first row for six layers in PCBWay's table of stacks. `stackup.py` has its sheets.
    "Layer stack: PCBWay 6 layers, 1.6 mm, No. 1 (1 oz inside, 2116 / 7628 / 2116)",
    "Print: white, both sides",
    "Order number: none on the board",
    "Openings: mill out the 2 inside the outline",
    # The openings are as large as the pads, also between the contacts of J6 0.5 mm apart.
    "Paste layers: final. Cut the stencil 1:1, 0.1 mm thick.",
    *(
        f"{part}: keep the solder mask between the contacts. The strips are 0.10 mm wide."
        for part in _FINE_CONTACTS
    ),
    # PCBWay wants the rails on the two longer sides.
    "Edge rails: on the two 400 mm sides, left and right seen from above",
    (
        "J6 (TYPE-C-31-M-12) reaches 0.3 mm past the lower side. That is intended: do not "
        "move it."
    ),
    "Assembly: both sides",
    (
        "Through-hole parts on the underside: C1 (16ZLH470MEFC8X11.5), "
        "C140 (16ZLH470MEFC8X11.5), J1 (2.54-2*20), J5 (TSW-114-08-T-S-RA), "
        "J7 (B2B-XH-A(LF)(SN))"
    ),
    "Surface parts on the underside with legs in holes: J6 (TYPE-C-31-M-12)",
    "A1 to H8 beside the sensors are names of chess squares, not of parts.",
)

FACTS = BoardFacts(
    planes=(
        {
            BoardNet.VBUS.label: (_POUR_MM2,),
            BoardNet.FIVE_VOLTS.label: (_POUR_MM2, _WAY_TO_THE_PI_MM2),
            BoardNet.LED_5V.label: (_POUR_MM2,),
        },
        _GROUND,
        {
            BoardNet.FIVE_VOLTS.label: (_STRIP_MM2,),
            BoardNet.LED_5V.label: (_SQUARES_MM2,),
        },
        {BoardNet.THREE_VOLTS_THREE.label: (_WHOLE_LAYER_MM2,)},
        _GROUND,
        {BoardNet.VBUS.label: (_POUR_MM2,)},
    ),
    holes={
        # ZHOURI drawing 2.54-2*N, revision A/1, sheet 1.
        Ref.HOST_GPIO_HEADER: {HoleSize(1.02, 1.02, plated=True): 40},
        # HRO drawing TYPE-C-31-M-12, revision A, "Recommend P.C.B layout".
        Ref.POWER_INPUT: {
            HoleSize(0.6, 1.7, plated=True): 2,
            HoleSize(0.6, 1.4, plated=True): 2,
            HoleSize(0.6, 0.6, plated=False): 2,
        },
        # Between the 1.02 mm of the Samtec TSW catalogue, page F-226, and the 1.1 mm of Wurth's.
        Ref.DISPLAY_CONNECTOR: {HoleSize(1.1, 1.1, plated=True): 14},
        # JST XH catalogue, page 1: 1.0 mm for two circuits, around a post of 0.64 mm.
        Ref.ROCKER_HEADER: {HoleSize(1.0, 1.0, plated=True): 2},
        # The same post, in a common pin header.
        Ref.UART_PADS: {HoleSize(1.0, 1.0, plated=True): 3},
        # Rubycon ZLH, page 1: leads of 0.6 mm. The 0.3 mm of play is this board's choice.
        Ref.FIVE_VOLT_BULK: {HoleSize(0.9, 0.9, plated=True): 2},
        Ref.LED_BULK: {HoleSize(0.9, 0.9, plated=True): 2},
    },
    limits=_SMALLEST_MM,
    note_lines=_NOTE_LINES,
)


def compare_order_files(board: Board, directory: Path, name: str) -> Comparison:
    """Compare the archive, the parts list and the placement list with the board."""
    return compare(board, FACTS, directory, name)
