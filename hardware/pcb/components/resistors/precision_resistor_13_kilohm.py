"""Yageo RT0603BRD0713KL: 13 kohm 0.1 % in 0603, foot of the over-voltage divider."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_13K_PRECISION

RES_13K_PRECISION_DEFINITION = chip_resistor_definition(RES_13K_PRECISION)


class PrecisionResistor13Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_13K_PRECISION_DEFINITION
    OHMS = 13_000
    TOLERANCE_PERCENT = 0.1
