"""Approved product: 11 mm M2.5 spacer between the board and the Pi.

The 8.5 mm socket on the Pi's pins leaves 11.04 mm between the two boards. Harwin
drawing R25-100XX02: at most 5.00 mm across flats; DigiKey's page says 5.50 mm.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

PI_SPACER = part(
    "PI_SPACER",
    "M2.5 female-female hex spacer, 11 mm, brass",
    "hex spacer M2.5 x 11",
    "Harwin",
    "R25-1001102",
    (5.0, 5.0, 11.0),
    "https://content.harwin.com/m/59ea9f8d8b59e3a8/original/DRG-01991-Technical-Drawing-Datasheet-R25-100-pdf.pdf",
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (Source(Distributor.DIGIKEY, "R25-1001102-ND", 4_249),),
        (
            "Wuerth 970110151: steel, 5.0 mm across flats",
            "RAF M1258-2545-SS: stainless steel, 4.5 mm across flats",
            "any M2.5 x 11 mm female-female spacer of at most 5.0 mm across flats",
        ),
    ),
)

PI_SPACER_LENGTH_MM = 11.0
# Over the corners of the hexagon.
PI_SPACER_OUTER_DIAMETER_MM = 5.78
