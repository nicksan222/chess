"""Yageo RC0603FR-0710KL: 10 kohm 1 % in 0603, pulls the slow signals."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_10K

RES_10K_DEFINITION = chip_resistor_definition(RES_10K)


class Resistor10Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_10K_DEFINITION
    OHMS = 10_000
    TOLERANCE_PERCENT = 1
