"""Yageo RC0603FR-0747KL: 47 kohm 1 % in 0603, upper half of the low-supply divider."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_47K

RES_47K_DEFINITION = chip_resistor_definition(RES_47K)


class Resistor47Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_47K_DEFINITION
    OHMS = 47_000
    TOLERANCE_PERCENT = 1
