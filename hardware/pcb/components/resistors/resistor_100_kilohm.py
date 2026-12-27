"""UNI-ROYAL 0603WAF1003T5E: 100 kohm 1 % in 0603, LED enable and eFuse fault pull."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_100K

RES_100K_DEFINITION = chip_resistor_definition(RES_100K)


class Resistor100Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_100K_DEFINITION
    OHMS = 100_000
    TOLERANCE_PERCENT = 1
