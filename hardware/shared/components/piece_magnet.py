"""Approved product: the magnet under every chess piece.

N35 to N42. The sensing margin is calculated, not measured: one square is tested on the
bench before the pieces are fitted.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

PIECE_MAGNET = part(
    "PIECE_MAGNET",
    "Neodymium disc 10 x 2 mm, axial, nickel plated, N42",
    "disc 10 x 2 mm",
    "supermagnete",
    "S-10-02-N",
    (10.0, 10.0, 2.0),
    "https://www.supermagnete.de/eng/disc-magnets-neodymium/disc-magnet-10mm-2mm_S-10-02-N",
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.SUPERMAGNETE, "S-10-02-N", 506_750),),
        (
            "first4magnets F670: 10 x 2 mm, N42, nickel plated, poles on the flat faces",
            "any 10 x 2 mm axial neodymium disc, N35 to N42",
        ),
    ),
)
