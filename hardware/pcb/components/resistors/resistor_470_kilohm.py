"""Yageo RC0603FR-07470KL: 470 kohm 1 % in 0603, share of ``+5V`` in the low-supply divider."""

from pcb.components.resistors.chip_resistor import (
    ChipResistor,
    chip_resistor_definition,
)
from shared.components import RES_470K

RES_470K_DEFINITION = chip_resistor_definition(RES_470K)


class Resistor470Kilohm(ChipResistor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = RES_470K_DEFINITION
    OHMS = 470_000
    TOLERANCE_PERCENT = 1
