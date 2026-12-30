"""Yageo RT0603BRD0718KL: 18 kohm 0.1 % in 0603, upper half of the over-voltage divider."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_18K_PRECISION

RES_18K_PRECISION_DEFINITION = chip_resistor_definition(RES_18K_PRECISION)


class PrecisionResistor18Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_18K_PRECISION_DEFINITION
    OHMS = 18_000
    TOLERANCE_PERCENT = 0.1
