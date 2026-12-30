"""Yageo RC0603FR-0727KL: 27 kohm 1 % in 0603, lower half of the low-supply divider."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_27K

RES_27K_DEFINITION = chip_resistor_definition(RES_27K)


class Resistor27Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_27K_DEFINITION
    OHMS = 27_000
    TOLERANCE_PERCENT = 1
