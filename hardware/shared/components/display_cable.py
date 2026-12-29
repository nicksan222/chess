"""Approved product: 50 mm flat cable between the board and the screen.

Contacts on the same side at both ends. The contacts are tin plated and Hirose recommends
gold for its connector, so the sample is checked first.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .chips import lcsc_datasheet
from .spec import part

DISPLAY_CABLE = part(
    "DISPLAY_CABLE",
    "18-pin 0.5 mm FFC, 50 mm, same-side contacts",
    "FFC 18P 0.5 mm",
    "JUSHUO",
    "JS05A-18P-050-4-8",
    datasheet=lcsc_datasheet("217a3ce8f6390f83d52468294f1f922a", "C2857498"),
    sourcing=Sourcing(
        date(2026, 12, 27),
        Lifecycle.NOT_STATED,
        (Source(Distributor.LCSC, "C2857498", 2_130),),
        (
            "Wurth 687618050002 (DigiKey 732-3563-ND): marked active, 20 in stock",
            "Molex 0151660185 (DigiKey WM11332-ND), 51 mm, only after 18 same-side contacts are confirmed: marked active, 1,022 in stock",
            "never JS05A-18P-120-4-8 (C5371216): 120 mm, for the DFR0669 screen",
        ),
    ),
)

DISPLAY_CABLE_LENGTH_MM = 50.0
DISPLAY_CABLE_WIDTH_MM = 9.5
