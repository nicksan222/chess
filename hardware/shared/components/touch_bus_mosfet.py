"""Approved product: N-channel MOSFET that joins the 3.3 V and the 5 V side of the touch bus.

The screen module pulls its two touch lines up to 5 V, and a Raspberry Pi bears 3.3 V. One
MOSFET in each line passes a low level both ways and keeps 5 V from the Pi. onsemi
BSS138LT1/D Rev. 8 (July 2013), p2: it opens between 0.5 and 1.5 V, and has at most 10 ohm at
2.75 V on the gate. SOT-23, p5: at most 2.64 mm over the leads, 3.04 mm long and 1.11 mm high.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

TOUCH_BUS_MOSFET = part(
    "TOUCH_BUS_MOSFET",
    "N-channel MOSFET 50 V, logic level gate",
    "SOT-23",
    "onsemi",
    "BSS138LT1G",
    (2.9, 1.3, 1.0),
    lcsc_datasheet("7f2d773fd4284d558538ebc799c27c6e", "C82045"),
    envelope_mm=(2.64, 3.04, 1.15),
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,
        (
            Source(Distributor.LCSC, "C82045", 214_140),
            Source(Distributor.DIGIKEY, "BSS138LT1GOSCT-ND", 697_034),
        ),
        (
            "onsemi BSS138 (C52895): opens between 0.8 and 1.5 V",
            "R+O BSS138 (C7420339): opens between 0.8 and 1.6 V",
            "any BSS138 in SOT-23 with the gate at pin 1, the source at 2 and the drain at 3",
            "never 2N7002: it may need 2.5 V to open",
        ),
    ),
)
