"""Yageo RC0603FR-07330RL: 330 ohm 1 % in 0603, in the other lines to the screen."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_330

RES_330_DEFINITION = chip_resistor_definition(RES_330)


class Resistor330Ohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_330_DEFINITION
    OHMS = 330
    TOLERANCE_PERCENT = 1
