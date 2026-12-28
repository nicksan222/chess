"""Yageo CC0603KRX7R9BB104: 100 nF 50 V X7R in 0603, the bypass of every chip."""

from pcb.components.capacitors.chip_capacitor import (
    ChipCapacitor,
    chip_capacitor_definition,
)
from shared.components import CAP_100N

CAP_100N_DEFINITION = chip_capacitor_definition(CAP_100N)


class Capacitor100Nanofarad(ChipCapacitor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = CAP_100N_DEFINITION
    FARADS = 100e-9
    RATED_VOLTS = 50
