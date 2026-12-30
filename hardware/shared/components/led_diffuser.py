"""Approved product: white film under every LED window, bought by specification.

Any thin, self-adhesive, white light-diffusing film, cut into 6 x 6 mm squares. The
named brand was hard to buy, so the text is the specification.
"""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

LED_DIFFUSER = part(
    "LED_DIFFUSER",
    "Thin self-adhesive white diffusion film, cut to 6 x 6 mm",
    "film 6 x 6 mm",
    "any maker",
    "white diffusion film, self-adhesive",
    purchase_unit="sheet",
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.STANDARD,
        (),
        ("LEE 216 or Rosco Cinegel 3026, each with thin double-sided tape",),
    ),
)

LED_DIFFUSER_SIDE_MM = 6.0
