"""UNI-ROYAL 0603WAF560JT5E: 56 ohm 1 % in 0603, terminates LED data and clock."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_56

RES_56_DEFINITION = chip_resistor_definition(RES_56)


class Resistor56Ohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_56_DEFINITION
    OHMS = 56
    TOLERANCE_PERCENT = 1
