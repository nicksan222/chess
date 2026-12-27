"""Samsung CL21A106KAYNNNE: 10 uF 25 V X5R in 0805, reservoir of the supply rails."""

from pcb.components.capacitors.chip_capacitor import (
    ChipCapacitor,
    chip_capacitor_definition,
)
from shared.components import CAP_10U

CAP_10U_DEFINITION = chip_capacitor_definition(CAP_10U)


class Capacitor10Microfarad(ChipCapacitor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = CAP_10U_DEFINITION
    FARADS = 10e-6
    RATED_VOLTS = 25
