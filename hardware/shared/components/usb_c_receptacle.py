"""Approved product: 16-contact USB-C socket, the board's only power input.

Power and CC contacts are used; the data contacts stay open. Shell legs go through the
board, so the socket keeps its hold when a cable is pulled. Its front stands 0.3 mm past
the board edge on purpose, to reach into the case opening.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

USB_C_RECEPTACLE = part(
    "USB_C_RECEPTACLE",
    "16-pin USB Type-C receptacle, through-hole shell legs",
    "USB-C 16P TYPE-C-31-M-12",
    "Korean Hroparts Electronics",
    "TYPE-C-31-M-12",
    (8.94, 7.35, 3.26),
    lcsc_datasheet("9e56b777c022540fcce7c7f67825f55e", "C165948"),
    envelope_mm=(8.94, 7.35, 3.31),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # HQonline says so.
        (
            # KiBot's table of corrections says 180, so look at J6 in the preview.
            Source(
                Distributor.LCSC, "C165948", 153_415, LibraryTurn(0, date(2026, 12, 27))
            ),
            # Listed under the maker's short name, HRO.
            Source(Distributor.HQONLINE, "CO0889048", 21_569),
        ),
        (
            "GCT USB4105-GF-A (DigiKey 275,480) on the same land, not the -060 version: its shell legs are too short",
        ),
    ),
)

USB_C_EDGE_OVERHANG_MM = 0.3
# Shell legs and solder on the far face: X x Y x height above that face, and how far
# their centre lies behind the body centre.
USB_C_TAILS_MM = (10.6, 6.3, 1.0)
USB_C_TAILS_OFFSET_MM = 1.175
