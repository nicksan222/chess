"""Samsung CL21A475KAQNNNE: 4.7 uF 25 V X5R in 0805, at the USB-C input."""

from pcb.components.capacitors.chip_capacitor import (
    ChipCapacitor,
    chip_capacitor_definition,
)
from shared.components import CAP_4U7

CAP_4U7_DEFINITION = chip_capacitor_definition(CAP_4U7)


class Capacitor4Point7Microfarad(ChipCapacitor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = CAP_4U7_DEFINITION
    FARADS = 4.7e-6
    RATED_VOLTS = 25
