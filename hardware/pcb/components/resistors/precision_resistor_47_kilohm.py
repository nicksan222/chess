"""Yageo RT0603BRD0747KL: 47 kohm 0.1 % in 0603, top of the over-voltage divider."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_47K_PRECISION

RES_47K_PRECISION_DEFINITION = chip_resistor_definition(RES_47K_PRECISION)


class PrecisionResistor47Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_47K_PRECISION_DEFINITION
    OHMS = 47_000
    TOLERANCE_PERCENT = 0.1
