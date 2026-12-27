"""Yageo RC0603FR-071K3L: 1.3 kohm 1 % in 0603, sets the eFuse current limit."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_1K3

RES_1K3_DEFINITION = chip_resistor_definition(RES_1K3)


class Resistor1Point3Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_1K3_DEFINITION
    OHMS = 1_300
    TOLERANCE_PERCENT = 1
