"""Yageo CC0603KRX7R9BB332: 3.3 nF 50 V X7R in 0603, two of them at the input switch."""

from pcb.components.capacitors.chip_capacitor import (
    ChipCapacitor,
    chip_capacitor_definition,
)
from shared.components import CAP_3N3

CAP_3N3_DEFINITION = chip_capacitor_definition(CAP_3N3)


class Capacitor3Point3Nanofarad(ChipCapacitor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = CAP_3N3_DEFINITION
    FARADS = 3.3e-9
    RATED_VOLTS = 50
