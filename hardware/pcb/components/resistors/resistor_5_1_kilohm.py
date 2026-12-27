"""UNI-ROYAL 0603WAF5101T5E: 5.1 kohm 1 % in 0603, USB-C sink resistor per CC pin."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_5K1

RES_5K1_DEFINITION = chip_resistor_definition(RES_5K1)


class Resistor5Point1Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_5K1_DEFINITION
    OHMS = 5_100
    TOLERANCE_PERCENT = 1
