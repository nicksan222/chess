"""Yageo RC0603FR-0724KL: 24 kohm 1 % in 0603, slows the gate of the input switch."""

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
