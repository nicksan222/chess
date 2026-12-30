"""Approved product: 2 x 20 female header, 8.5 mm high (Pi plugs in from below).

8.5 mm is the insulator height that sets the distance between the board and the Pi, and
with it the 11 mm spacers. ZHOURI drawing 2.54-2*N: length 51.05 +-0.2 mm, height
8.5 +-0.2 mm, 2.5 A per contact. The land pattern is drawn as seen from the top of the
board, so its long side runs along Y at zero rotation.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

PI_SOCKET = part(
    "PI_SOCKET",
    "2x20 2.54 mm female header, 8.5 mm high",
    "2x20 P2.54 socket 8.5 mm",
    "ZHOURI",
    "2.54-2*20",
    (51.05, 5.08, 8.5),
    lcsc_datasheet("3b14debf07a36a1891d4e7bca44d0f5d", "C2977589"),
    envelope_mm=(5.1, 51.3, 8.7),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C2977589", 23_970),),
        (
            "Sullins PPPC202LFBN-RC (C3322233): marked active, 47,349 at DigiKey",
            "Megastar ZX-PM2.54-2-20PY (C7499354)",
            "Harwin M20-7832042: marked active, 63 at DigiKey",
            "any 2 x 20 socket with gold contacts, 2.54 mm pitch, straight pins, 8.5 mm high",
            (
                "never one with tin contacts, such as Harwin M20-7832046: two contacts carry the "
                "whole supply of the Pi"
            ),
        ),
    ),
)

# Solder tails on the far face: X x Y x height above that face.
PI_SOCKET_TAILS_MM = (4.6, 50.3, 1.6)
