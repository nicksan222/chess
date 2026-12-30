"""Yageo RT0603BRD075K1L: 5.1 kohm 0.1 % in 0603, lower half of the over-voltage divider."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_5K1_PRECISION

RES_5K1_PRECISION_DEFINITION = chip_resistor_definition(RES_5K1_PRECISION)


class PrecisionResistor5Point1Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_5K1_PRECISION_DEFINITION
    OHMS = 5_100
    TOLERANCE_PERCENT = 0.1
