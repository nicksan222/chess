"""Pins of the TLV431 shunt reference (onsemi TLV431A/D Rev. 28, page 1).

Diodes (DS32088 Rev. 9) and TI (SLVS139Z, table 4-1) have the same pins. The board joins the
reference with the cathode. The part then holds 1.24 V between them and the anode, and one
with these two pins exchanged would do the same.
"""

from enum import StrEnum


class ShuntReferencePin(StrEnum):
    """SOT-23 pins by function."""

    REFERENCE = "1"
    CATHODE = "2"
    ANODE = "3"
