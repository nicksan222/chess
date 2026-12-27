"""Approved product: HCTL 18-contact 0.5 mm flat-cable connector for the screen.

It touches the cable on both sides, so a cable turned over still connects. Makers number
the contacts from opposite ends: `DisplayConnectorPin` names them by signal instead.
HCTL drawing HC-FPC-05-09-NRLTAG rev A: housing 11.00 +-0.15 mm wide, 3.5 mm deep and
1.0 mm high, 1.55 mm with the lever up. The envelope keeps 5.0 mm of depth free for the
swing of the lever. Zero orientation: mouth towards -Y, contact 1 at -X.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

DISPLAY_CONNECTOR = part(
    "DISPLAY_CONNECTOR",
    "18-pin 0.5 mm FPC connector, contacts both sides, flip lock",
    "FPC 18P 0.5 mm FH34 land",
    "HCTL",
    "HC-FPC-05-09-18RLTAG",
    (11.0, 3.5, 1.0),
    lcsc_datasheet("94239c3bf870fbd9168a2953a20da7e1", "C5213754"),
    envelope_mm=(11.15, 5.0, 1.65),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (
            Source(
                Distributor.LCSC,
                "C5213754",
                14_820,
                LibraryTurn(180, date(2026, 12, 27)),
            ),
        ),
        (
            "Hirose FH34SRJ-18S-0.5SH(50) (DigiKey 13,794), marked active, on the same land",
        ),
    ),
)

DISPLAY_CONTACT_COUNT = 18
DISPLAY_CONTACT_PITCH_MM = 0.5
