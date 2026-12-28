"""Shared pin semantics of the rocker header and the UART pads."""

from enum import StrEnum


class RockerHeaderPin(StrEnum):
    """The two rocker contacts; the rocker works either way round."""

    SUPPLY = "1"
    ENABLE = "2"


class UartPadPin(StrEnum):
    """Plated holes for a serial console, named from the Pi's side.

    Bare copper, so there is no approved product.
    """

    GROUND = "1"
    PI_TRANSMIT = "2"
    PI_RECEIVE = "3"
