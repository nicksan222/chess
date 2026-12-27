"""Reusable electrical component kinds independent of any particular board.

Each class adds its electrical facts to ``BoardComponent``. A board author
still provides the exact product, land pattern, placement and connections when
placing one instance with ``Circuit.place``. These generic kinds deliberately
contain no board-specific part number or location.
"""

from .capacitor import Capacitor, CapacitorPin
from .resistor import Resistor, ResistorPin

__all__ = (
    "Capacitor",
    "CapacitorPin",
    "Resistor",
    "ResistorPin",
)
