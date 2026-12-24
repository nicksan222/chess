"""What each copper layer of the board carries."""

from pcb.board.nets import BoardNet
from pcb.harness import CopperLayer

COPPER_LAYERS = 8

PLANES = {
    CopperLayer.INNER_1: BoardNet.GROUND,
    CopperLayer.INNER_2: BoardNet.FIVE_VOLTS,
    CopperLayer.INNER_3: BoardNet.THREE_VOLTS_THREE,
    CopperLayer.INNER_6: BoardNet.LED_5V,
}
