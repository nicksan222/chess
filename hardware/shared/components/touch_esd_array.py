"""Approved product: ProTek SRV05-4 four-line ESD array for the touch lines.

The footprint is always placed; fitting the part is optional and decided on the
prototype. ProTek data sheet 05150.R16, p2: 5.0 V stand-off, and at most 5.0 pF from a
line to ground. The 10 kohm pull-ups allow about 118 pF on the bus at 100 kHz
(calculated). SOT-23-6, p6: at most 3.05 mm long, 3.00 mm over the leads and 1.45 mm
high with its standoff.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

TOUCH_ESD_ARRAY = part(
    "TOUCH_ESD_ARRAY",
    "4-line 5 V ESD protection array",
    "SOT-23-6",
    "ProTek Devices",
    "SRV05-4-P-T7",
    (2.93, 1.63, 1.1),
    lcsc_datasheet("0b2cf2fdd2f14e66be3175076b23ed3e", "C85364"),
    envelope_mm=(3.0, 3.05, 1.45),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.ACTIVE,  # HQonline says so. DigiKey does not list the part.
        (
            Source(
                Distributor.LCSC,
                "C85364",
                174_870,
                LibraryTurn(180, date(2026, 12, 27)),
            ),
            Source(Distributor.HQONLINE, "PD0000348", 45_480),
        ),
        (
            "R+O SRV05-4 (C7420376): the same pins, stand-off voltage and land, but with library turn 270 because JLCPCB draws it a quarter turn away",
        ),
    ),
)
