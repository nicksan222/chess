"""Approved product: SMBJ20A one-way surge clamp on the USB-C input.

The cathode connects to VBUS. Its 20 V stand-off voltage keeps it from conducting, and
overheating, even if a faulty charger puts the highest fixed USB voltage on the plug. It limits
a spike to 32.4 V at 18.6 A, so on its own it does not keep the eFuse below its 28 V.
SMB over the leads: 5.60 x 3.95 x 2.45 mm at most (MDD SMBJ sheet).
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

TVS_20V = part(
    "TVS_20V",
    "600 W 20 V unidirectional TVS",
    "SMB (DO-214AA)",
    "MDD (Microdiode Semiconductor)",
    "SMBJ20A",
    (5.3, 3.6, 2.3),
    lcsc_datasheet("2fdb55289569ebfc0bc21eab3853afe6", "C364296"),
    envelope_mm=(5.6, 3.95, 2.45),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # DigiKey says so.
        (
            Source(
                Distributor.LCSC, "C364296", 146_010, LibraryTurn(0, date(2026, 12, 27))
            ),
            # Another seller's, by the reel of 3,000.
            Source(Distributor.DIGIKEY, "3372-SMBJ20ATR-ND", 9_000),
        ),
        ("any SMBJ20A, for example BORN C151922; never the two-way SMBJ20CA",),
    ),
)
