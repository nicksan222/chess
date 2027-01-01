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

# PCBWay's table of standard stacks, pcbway.com/multi-layer-laminated-structure.html, read on
# 2026-12-29: 6 layers, 1.6 mm, number 1, "Regular". It is meant for inner layers that keep
# more than 60 % of their copper, and `stackup_test.py` measures how much these keep. The
# thicknesses are those after pressing. All copper is 1 oz, the outer one once it is plated.
LAYER_COPPER_MM = 0.035
# The sheet between a track on an outer face and its ground plane, on both faces.
OUTER_DIELECTRIC = Dielectric(height_mm=0.1195, epsilon_r=4.45)
_OUTER_PREPREG = ("2116 RC58%", OUTER_DIELECTRIC.epsilon_r)
_MIDDLE_PREPREG = ("7628 RC46%", 4.74)
_CORE = ("FR4", 4.6)
# What the table's 1.55 mm for the finished board leave for each mask. It does not say what the
# mask is made of, so its permittivity is a common value.
SOLDER_MASK = Dielectric(height_mm=0.033, epsilon_r=3.8)
_MASK = (SOLDER_MASK.height_mm, "Solder mask", SOLDER_MASK.epsilon_r)


def _copper(name: str) -> StackLayer:
    return StackLayer(name, StackKind.COPPER, LAYER_COPPER_MM)


def _prepreg(name: str, thickness_mm: float, material: tuple[str, float]) -> StackLayer:
    return StackLayer(name, StackKind.PREPREG, thickness_mm, *material)


STACKUP = Stackup(
    (
        StackLayer("F.Mask", StackKind.SOLDER_MASK, *_MASK),
        _copper("F.Cu"),
        _prepreg("Prepreg 1", OUTER_DIELECTRIC.height_mm, _OUTER_PREPREG),
        _copper("In1.Cu"),
        StackLayer("Core 1", StackKind.CORE, 0.43, *_CORE),
        _copper("In2.Cu"),
        _prepreg("Prepreg 2", 0.175, _MIDDLE_PREPREG),
        _copper("In3.Cu"),
        StackLayer("Core 2", StackKind.CORE, 0.43, *_CORE),
        _copper("In4.Cu"),
        _prepreg("Prepreg 3", OUTER_DIELECTRIC.height_mm, _OUTER_PREPREG),
        _copper("B.Cu"),
        StackLayer("B.Mask", StackKind.SOLDER_MASK, *_MASK),
    ),
    finish="ENIG",
    # Black or white would break off between the contacts of J6 and of the expanders.
    mask_color="Green",
)
COPPER_LAYERS = STACKUP.copper_count()
# How thick the copper of a layer is, for the calculated losses of the supply rails.
COPPER_MM = {
    CopperLayer.TOP: LAYER_COPPER_MM,
    CopperLayer.INNER_1: LAYER_COPPER_MM,
    CopperLayer.INNER_2: LAYER_COPPER_MM,
    CopperLayer.INNER_3: LAYER_COPPER_MM,
    CopperLayer.INNER_4: LAYER_COPPER_MM,
    CopperLayer.BOTTOM: LAYER_COPPER_MM,
}
