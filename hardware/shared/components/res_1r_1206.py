"""Approved product: 1 ohm 1206 pulse-proof resistor, damps the USB input.

It sits between the large input capacitor and ground. Without it, a cable that is plugged
in live rings against that capacitor, far above the supply voltage. The whole inrush
passes through it: some hundred watts for a few microseconds, which an ordinary 1206 does
not stand. In normal use it stays cold.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import RESISTOR_1206, lcsc_datasheet
from .spec import part

# Vishay 20043 (2021-09-08), p9: 3.1 +-0.20 x 1.6 +-0.15 x 0.5 +-0.15 mm.
RES_1R_1206 = part(
    "RES_1R_1206",
    "1 ohm 1 % 0.75 W pulse-proof thick-film resistor",
    RESISTOR_1206.package,
    "Vishay",
    "CRCW12061R00FKEAHP",
    (3.1, 1.6, 0.5),
    lcsc_datasheet("70e99cdc272b25c1326e86f9599283f7", "C844653"),
    envelope_mm=(3.3, 1.75, 0.65),
    sourcing=Sourcing(
        date(2026, 12, 28),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(
                Distributor.LCSC, "C844653", 55_940, LibraryTurn(0, date(2026, 12, 28))
            ),
            Source(Distributor.DIGIKEY, "541-1.00UCT-ND", 90_235),
        ),
        ("never an ordinary 1206: the pulse of a live plug would overload it",),
    ),
)
