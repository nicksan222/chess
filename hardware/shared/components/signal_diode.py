"""Approved product: Diodes 1N4148W-7-F signal diode, two of them at the input switch.

Diodes DS30086 Rev. 32: 100 V, 300 mA, at most 50 uA of leakage at 75 V and 150 C. SOD-123
over the leads: 3.85 mm along, 1.70 mm across and 1.35 mm high.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

SIGNAL_DIODE = part(
    "SIGNAL_DIODE",
    "Signal diode, 100 V, 300 mA",
    "SOD-123",
    "Diodes Incorporated",
    "1N4148W-7-F",
    (3.65, 1.55, 1.05),
    lcsc_datasheet("1b68ba5bbe60536ab9e37af62c757860", "C83528"),
    envelope_mm=(3.85, 1.7, 1.35),
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,  # DigiKey says so, with none in stock.
        (Source(Distributor.LCSC, "C83528", 79_140),),
        (
            "Vishay 1N4148W-HE3-08 (C117823): 75 V, 150 mA, SOD-123",
            "Semtech 1N4148W (C81598): 75 V, 150 mA, SOD-123",
        ),
    ),
)
