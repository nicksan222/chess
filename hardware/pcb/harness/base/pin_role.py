"""What a package terminal does electrically, so KiCad's rule check can judge it."""

from enum import StrEnum


class PinRole(StrEnum):
    """The electrical role of one terminal, read from its datasheet.

    The values are KiCad's own pin types. A role states what the pin does inside
    its package, not how the board uses it: a regulator output is
    ``POWER_OUTPUT`` even while it is left open, and a connector contact is
    ``PASSIVE`` even when it carries a supply.
    """

    POWER_INPUT = "power_in"
    POWER_OUTPUT = "power_out"
    INPUT = "input"
    OUTPUT = "output"
    BIDIRECTIONAL = "bidirectional"
    OPEN_DRAIN = "open_collector"
    TRI_STATE = "tri_state"
    PASSIVE = "passive"
    UNCONNECTED = "no_connect"
