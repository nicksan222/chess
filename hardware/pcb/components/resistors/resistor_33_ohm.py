"""Yageo RC0603FR-0733RL: 33 ohm 1 % in 0603, in the clock and the data of the LEDs."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_33

RES_33_DEFINITION = chip_resistor_definition(RES_33)


class Resistor33Ohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_33_DEFINITION
    OHMS = 33
    TOLERANCE_PERCENT = 1
