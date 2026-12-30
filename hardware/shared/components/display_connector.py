"""Approved product: 14 right-angle pins, 2.54 mm apart, for the ribbon of the screen.

Several makers build this header alike: 0.64 mm square pins, the free ends 6 mm long, and one
strip of plastic, 35.56 +-0.4 mm long. From the holes to its front they differ: 4.06 mm at
Samtec (catalogue page F-226), 4.04 mm at Wurth, 4.3 +-0.2 mm at Kinghelm and 4.4 +-0.25 mm
at XFCN. The envelope holds them all. Zero orientation: free ends towards +X, pin 1 at +Y.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

DISPLAY_CONNECTOR = part(
    "DISPLAY_CONNECTOR",
    "14-pin 2.54 mm pin header, right angle",
    "1x14 P2.54 pin header, right angle",
    "Samtec",
    "TSW-114-08-T-S-RA",
    (4.38, 35.56, 2.54),
    "https://suddendocs.samtec.com/catalog_english/tsw_th.pdf",
    envelope_mm=(5.5, 36.0, 2.6),
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.ACTIVE,
        (Source(Distributor.DIGIKEY, "612-TSW-114-08-T-S-RA-ND", 326),),
        (
            "XFCN PZ254R-11-14P (C41413623)",
            "Kinghelm KH-2.54PH90-1X14P-L13.8 (C2905430)",
            "Wurth 61301411021 (DigiKey 732-5344-ND): marked active, none in stock",
            "any 1 x 14 right-angle header, 2.54 mm pitch, 0.64 mm square pins, free ends 5.8 to 6.3 mm long, plastic front at most 4.65 mm from the holes",
        ),
    ),
)

# From the middle of the envelope to the row of holes, along X at zero rotation.
DISPLAY_CONNECTOR_HOLES_X_MM = -1.9
# Pins and solder on the far face: X x Y x height above that face. The longest pins reach
# 3.25 mm below the plastic (XFCN), and the board is at least 1.6 mm thick.
DISPLAY_CONNECTOR_TAILS_MM = (1.7, 34.72, 1.65)
