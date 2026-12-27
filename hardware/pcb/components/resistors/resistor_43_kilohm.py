"""UNI-ROYAL 0603WAF4302T5E: 43 kohm 1 % in 0603, sets the LED switch limit."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_43K

RES_43K_DEFINITION = chip_resistor_definition(RES_43K)


class Resistor43Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_43K_DEFINITION
    OHMS = 43_000
    TOLERANCE_PERCENT = 1
