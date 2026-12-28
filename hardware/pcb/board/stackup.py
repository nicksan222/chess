"""What each copper layer of the board carries, and the stack it is pressed into.

    F.Cu   signals, power pours of the control strip
    In1    ground
    In2    +5V in the strip, LED_5V under the squares
    In3    +3V3
    In4    ground
    B.Cu   signals

Both signal layers have ground right beside them, so the return current of a fast line
always finds its way next to the line.

Six layers are enough as long as KiCad's rule check finds nothing and the supply losses, the
rise times and the ground beside the clocks keep the limits of `copper_checks.py`. Every
generation calculates them from the routed copper and writes them to `generation.log`.
"""

from pcb.board.nets import BoardNet
from pcb.harness import CopperLayer
from pcb.harness.base.pcbnew.stackup import (
    Dielectric,
    StackKind,
    StackLayer,
    Stackup,
)

SIGNALS = (CopperLayer.TOP, CopperLayer.BOTTOM)
# Every net that has a plane or a part of one.
PLANE_NETS = (
    BoardNet.GROUND,
    BoardNet.FIVE_VOLTS,
    BoardNet.LED_5V,
    BoardNet.THREE_VOLTS_THREE,
)

# JLCPCB's table of the stack JLC06161H-7628, jlcpcb.com/impedance, read on 2026-12-27:
# 1 oz outside, 0.5 oz inside, one 7628 sheet between two cores.
OUTER_COPPER_MM = 0.035
INNER_COPPER_MM = 0.0152
_MASK = ("Solder mask", 3.8)
_PREPREG = ("7628", 4.4)
# The sheet between a track on an outer face and its ground plane, on both faces.
OUTER_DIELECTRIC = Dielectric(height_mm=0.2104, epsilon_r=_PREPREG[1])
_CORE = ("FR4", 4.6)


def _copper(name: str, thickness_mm: float = INNER_COPPER_MM) -> StackLayer:
    return StackLayer(name, StackKind.COPPER, thickness_mm)


STACKUP = Stackup(
    (
        StackLayer("F.Mask", StackKind.SOLDER_MASK, 0.0305, *_MASK),
        _copper("F.Cu", OUTER_COPPER_MM),
        StackLayer(
            "Prepreg 1", StackKind.PREPREG, OUTER_DIELECTRIC.height_mm, *_PREPREG
        ),
        _copper("In1.Cu"),
        StackLayer("Core 1", StackKind.CORE, 0.4, *_CORE),
        _copper("In2.Cu"),
        StackLayer("Prepreg 2", StackKind.PREPREG, 0.2028, *_PREPREG),
        _copper("In3.Cu"),
        StackLayer("Core 2", StackKind.CORE, 0.4, *_CORE),
        _copper("In4.Cu"),
        StackLayer(
            "Prepreg 3", StackKind.PREPREG, OUTER_DIELECTRIC.height_mm, *_PREPREG
        ),
        _copper("B.Cu", OUTER_COPPER_MM),
        StackLayer("B.Mask", StackKind.SOLDER_MASK, 0.0305, *_MASK),
    ),
    finish="ENIG",
    # Black or white would break off between the pins of the two finest connectors.
    mask_color="Green",
)
COPPER_LAYERS = STACKUP.copper_count()
# How thick the copper of a layer is, for the calculated losses of the supply rails.
COPPER_MM = {
    CopperLayer.TOP: OUTER_COPPER_MM,
    CopperLayer.INNER_1: INNER_COPPER_MM,
    CopperLayer.INNER_2: INNER_COPPER_MM,
    CopperLayer.INNER_3: INNER_COPPER_MM,
    CopperLayer.INNER_4: INNER_COPPER_MM,
    CopperLayer.BOTTOM: OUTER_COPPER_MM,
}
