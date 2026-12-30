"""Approved product: Diodes DMP4015SSS-13 P-channel MOSFET, between the USB input and `+5V`.

Diodes DS35416 Rev. 12-2 (July 2022): 40 V between drain and source, 25 V at the gate, a
threshold of 1.5 to 2.5 V and at most 15 mohm at 25 C with 4.5 V at the gate (page 2). SO-8 over
the leads (page 6): 6.10 mm across, 4.95 mm along, and 1.70 mm high with the gap below the body.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

INPUT_TRANSISTOR = part(
    "INPUT_TRANSISTOR",
    "P-channel MOSFET, 40 V, 15 mohm at 4.5 V",
    "SO-8",
    "Diodes Incorporated",
    "DMP4015SSS-13",
    (4.9, 3.9, 1.6),
    lcsc_datasheet("19b936e8aaad58ba454a2e7ac30d95ed", "C508210"),
    envelope_mm=(6.1, 4.95, 1.7),
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(Distributor.LCSC, "C508210", 6_115),
            Source(Distributor.DIGIKEY, "DMP4015SSS-13DICT-ND", 41_749),
        ),
        (
            "Vishay SQ4401CEY-T1_GE3: the same pins, 40 V, 20 V at the gate, 23 mohm at 4.5 V, threshold from 1.5 V, 0.05 mm higher; the calculations cover both; marked active, 36,180 at DigiKey, not found at LCSC",
            "never a part whose threshold can be below 1.5 V: the board would switch off again while it starts",
            "never a part whose gate stands less than 20 V: a wrong charger may put 20 V on the input",
            "never a part that a pulse of 10 ms heats by more than 2 K/W: a short on +5V that stays would overheat it, as it would the AOS AO4485 with 7 K/W",
        ),
    ),
)
