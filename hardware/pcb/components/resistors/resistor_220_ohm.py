"""UNI-ROYAL 0805W8F2200T5E: 220 ohm 1 % in 0805, in series with the power rocker."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_220_0805

RES_220_0805_DEFINITION = chip_resistor_definition(RES_220_0805)


class Resistor220Ohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_220_0805_DEFINITION
    OHMS = 220
    TOLERANCE_PERCENT = 1
