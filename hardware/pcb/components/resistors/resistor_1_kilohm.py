"""Yageo RC0603FR-071KL: 1 kohm 1 % in 0603, in slow lines and at the LED buffer."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_1K

RES_1K_DEFINITION = chip_resistor_definition(RES_1K)


class Resistor1Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_1K_DEFINITION
    OHMS = 1_000
    TOLERANCE_PERCENT = 1
