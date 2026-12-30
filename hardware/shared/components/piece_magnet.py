"""Approved product: the magnet under every chess piece.

It has to switch the sensor under its own piece, and all pieces around an empty square
together must not hold that square's sensor. Few sizes do both: 5 x 2 mm is too strong and
5 x 1 mm too weak. `hardware/pcb/board/tests/piece_field_test.py` calculates it, nothing is
measured yet. The disc is thin, so heat above about 60 °C can weaken it for good.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

PIECE_MAGNET = part(
    "PIECE_MAGNET",
    "Neodymium disc 6 x 1 mm, axial, nickel plated, N45",
    "disc 6 x 1 mm",
    "supermagnete",
    "S-06-01-N",
    (6.0, 6.0, 1.0),
    "https://www.supermagnete.de/eng/disc-magnets-neodymium/disc-magnet-6mm-1mm_S-06-01-N",
    sourcing=Sourcing(
        date(2026, 12, 28),
        Lifecycle.NOT_STATED,
        (Source(Distributor.SUPERMAGNETE, "S-06-01-N", 115_060),),
        (
            "first4magnets F306 (never F306DM): 6 x 1 mm, N42, poles on the flat faces",
            "JC Magnetics JCN52-DSC6-1: 6 x 1 mm, N52, poles on the flat faces",
            "any 6 x 1 mm axial neodymium disc, N42 to N52",
        ),
    ),
)

# Both shops state it, for the diameter and for the thickness.
PIECE_MAGNET_TOLERANCE_MM = 0.1
# At 20 °C, from the weakest N42 to the strongest N52 that a maker allows.
PIECE_MAGNET_REMANENCE_TESLA = (1.28, 1.48)
# How the magnet may sit in the foot of a piece: its lower face above the underside of the
# foot, and its middle beside the middle of the foot, along each side.
PIECE_MAGNET_RECESS_MAX_MM = 0.2
PIECE_MAGNET_OFF_CENTRE_MAX_MM = 0.5
