"""Yageo CC0603KRX7R9BB103: 10 nF 50 V X7R in 0603, filter and soft start of the input switch."""

from pcb.components.capacitors.chip_capacitor import (
    ChipCapacitor,
    chip_capacitor_definition,
)
from shared.components import CAP_10N

CAP_10N_DEFINITION = chip_capacitor_definition(CAP_10N)


class Capacitor10Nanofarad(ChipCapacitor):
    """Place this exact part; its value and package cannot be selected by callers."""

    DEFINITION = CAP_10N_DEFINITION
    FARADS = 10e-9
    RATED_VOLTS = 50
