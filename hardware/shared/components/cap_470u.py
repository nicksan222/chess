"""Approved product: Rubycon ZLH 470 uF 16 V radial capacitor (bulk, underside).

One holds `+5V` and one `LED_5V` through load steps. Rubycon ZLH series, 8 x 11.5 mm can:
diameter +0.5, length +1.5 at most, 3.5 mm lead pitch, 945 mA ripple.
"""

from datetime import date

from shared.sourcing import Distributor, LibraryTurn, Lifecycle, Source, Sourcing

from .spec import part

CAP_470U = part(
    "CAP_470U",
    "470 uF 16 V low-impedance aluminium electrolytic",
    "radial 8 x 11.5 mm P3.5",
    "Rubycon",
    "16ZLH470MEFC8X11.5",
    (8.0, 8.0, 11.5),
    "https://www.rubycon.co.jp/wp-content/uploads/catalog-aluminum/ZLH.pdf",
    envelope_mm=(8.5, 8.5, 13.0),
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (
            Source(
                Distributor.LCSC, "C109066", 88_719, LibraryTurn(0, date(2026, 12, 27))
            ),
            Source(Distributor.DIGIKEY, "1189-1859-ND", 19_539),
        ),
    ),
)

CAP_470U_LEAD_PITCH_MM = 3.5
# Solder joints on the far face: X x Y x height above that face.
CAP_470U_TAILS_MM = (5.3, 1.8, 1.6)
