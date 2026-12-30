"""Approved product: JST XH 2-pin header for the ready-made rocker lead.

2.5 mm XH mates with the lead's plug; a 2.0 mm PH header does not. The body is 9.8 mm
high with the plug inserted (JST XH sheet).
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

ROCKER_HEADER = part(
    "ROCKER_HEADER",
    "2-pin 2.5 mm XH header, vertical",
    "JST XH 2P vertical",
    "JST",
    "B2B-XH-A(LF)(SN)",
    (7.4, 5.75, 9.8),
    lcsc_datasheet("51bbcb0476af7caf7f697437212da775", "C158012"),
    envelope_mm=(7.4, 5.75, 9.8),
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (
            Source(Distributor.LCSC, "C158012", 240_644),
            Source(Distributor.DIGIKEY, "455-B2B-XH-A-ND", 149_127),
        ),
        (
            "Megastar ZX-XH2.54-2PZZ (C7429632): the same plug, its pitch is 2.5 mm",
            "XUNPU WAFER-XH2.54-2PZZ (C5359631): the same plug, its pitch is 2.5 mm",
            "never a 2.0 mm PH header",
        ),
    ),
)

# Solder tails on the far face: X x Y x height above that face.
ROCKER_HEADER_TAILS_MM = (5.0, 2.5, 1.6)
