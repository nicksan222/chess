"""Yageo RC1206FR-7W1KL: 1 kohm 1 % 0.5 W in 1206, load of the rocker contacts."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_1K_1206

RES_1K_1206_DEFINITION = chip_resistor_definition(RES_1K_1206)


class Resistor1Kilohm1206(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_1K_1206_DEFINITION
    OHMS = 1_000
    TOLERANCE_PERCENT = 1
