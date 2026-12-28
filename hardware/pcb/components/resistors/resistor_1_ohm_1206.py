"""Vishay CRCW12061R00FKEAHP: 1 ohm 1 % pulse-proof in 1206, damps the USB input."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_1R_1206

RES_1R_1206_DEFINITION = chip_resistor_definition(RES_1R_1206)


class Resistor1Ohm1206(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_1R_1206_DEFINITION
    OHMS = 1
    TOLERANCE_PERCENT = 1
