"""Approved product: resettable fuse in the 5 V line of the screen (Littelfuse 1206L020YR).

A ribbon that sits one pin off puts 5 V on the ground of the module. The fuse then turns hot
and lets only a trickle pass, until the board is switched off. Littelfuse 1206L sheet
(2016-08-22), p1 and p2: holds 0.20 A at 20 C and 0.14 A at 60 C, trips at 0.42 A, 24 V, 0.65
to 2.60 ohm, 0.6 W while tripped. The module draws 0.1 A. The envelope is the one of the largest
substitute.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

SCREEN_FUSE = part(
    "SCREEN_FUSE",
    "Resettable fuse 0.20 A hold, 0.42 A trip, 24 V",
    "1206 (3216 metric)",
    "Littelfuse",
    "1206L020YR",
    (3.2, 1.65, 0.75),
    lcsc_datasheet("f74fa10d0d9f7b4feb253b12c23ed52a", "C207035"),
    envelope_mm=(3.6, 1.9, 1.0),
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,
        (
            Source(Distributor.LCSC, "C207035", 17_410),
            Source(Distributor.DIGIKEY, "F2109CT-ND", 63_868),
        ),
        (
            "Bourns MF-NSMF020X-2 (C210358): 30 V, 0.60 to 3.30 ohm, marked active, 28,165 at DigiKey",
            "TECHFUSE nSMD020-30V (C69680): 0.35 to 2.70 ohm",
            "FUZETEC FSMD020-1206-R (C220145): 0.60 to 2.50 ohm",
            "BHFUSE BSMD1206-020-30V (C883118): 0.35 to 2.70 ohm",
            "any 1206 resettable fuse with 0.20 A hold current, a trip current of at most 0.46 A, at least 6 V, 0.35 to 3.30 ohm",
        ),
    ),
)

# The widest limits of the five fuses named here, so that the circuit and its tests count with
# whichever one is fitted: the least that one of them carries for ever at 60 C, the most that one
# carries before it is sure to trip, and the most that it turns into heat then. Littelfuse as
# above; Bourns MF-NSMF Rev. W, p1 and p2; TECHFUSE nSMD020-30V, p2; FUZETEC PQ18-01E C1, p1 and
# p3; BHFUSE BSMD1206 (2025), p2 and p5.
SCREEN_FUSE_OHMS = (0.35, 3.30)
SCREEN_FUSE_HOLD_AMPS = 0.14
SCREEN_FUSE_TRIP_AMPS = 0.46
SCREEN_FUSE_TRIPPED_WATTS = 0.6
