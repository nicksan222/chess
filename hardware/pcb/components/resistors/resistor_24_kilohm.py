"""UNI-ROYAL 0603WAF2402T5E: 24 kohm 1 % in 0603, foot of the eFuse enable divider."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_24K

RES_24K_DEFINITION = chip_resistor_definition(RES_24K)


class Resistor24Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_24K_DEFINITION
    OHMS = 24_000
    TOLERANCE_PERCENT = 1
