"""Approved product: onsemi TLV431BSN1T1G, the 1.24 V reference of the input switch.

onsemi TLV431A/D Rev. 28: 1.228 to 1.252 V from -40 to 85 C, and it needs 0.1 mA. The substitutes
have the same pins, and 1.227 to 1.253 V from 0 to 70 C. The board joins the reference with the
cathode, so a part that exchanges the two would work as well. SOT-23 over the leads: 2.64 mm
across, 3.04 mm along and at most 1.12 mm high.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

SHUNT_REFERENCE = part(
    "SHUNT_REFERENCE",
    "1.24 V 0.5 % shunt reference",
    "SOT-23-3",
    "onsemi",
    "TLV431BSN1T1G",
    (2.9, 1.3, 1.0),
    lcsc_datasheet("d6005e7aae2dd989e798a496e750cd34", "C91075"),
    envelope_mm=(2.64, 3.04, 1.12),
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,  # DigiKey says so, with none in stock.
        (Source(Distributor.LCSC, "C91075", 4_400),),
        (
            "Diodes TLV431BFTA (C189220): 0.5 %, SOT-23",
            "TI TLV431BCDBZR (C2156583): 0.5 %, SOT-23, 1,171 at LCSC",
            (
                "never a TLV431A, nor TI TLV431BI or TLV431BQ: their voltage varies more, so the board "
                "may restart, or guard the Pi too late"
            ),
            "never a TL431: 2.5 V, twice the voltage of this one",
        ),
    ),
)
