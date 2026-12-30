"""Yageo CC0603KRX7R9BB102: 1 nF 50 V X7R in 0603, filter of the over-voltage divider."""

from pcb.components.capacitors.chip_capacitor import (
    ChipCapacitor,
    chip_capacitor_definition,
)
from shared.components import CAP_1N

CAP_1N_DEFINITION = chip_capacitor_definition(CAP_1N)


class Capacitor1Nanofarad(ChipCapacitor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = CAP_1N_DEFINITION
    FARADS = 1e-9
    RATED_VOLTS = 50
