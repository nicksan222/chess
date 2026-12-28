"""Approved product: the power rocker in the case wall (wired to the rocker header).

E-Switch drawing 38-RA11131121 rev H. It switches the eFuse's enable line, about 4 mA,
never the supply current. Two parts-search sites call the RA1113 family obsolete;
DigiKey marks it active.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

POWER_SWITCH = part(
    "POWER_SWITCH",
    "Panel snap-in SPST rocker switch, 0.187 in quick-connect tabs, marked",
    "panel snap-in rocker",
    "E-Switch",
    "RA11131121",
    (18.9, 11.6, 12.9),
    "https://configured-product-images.s3.amazonaws.com/2D/specs/RA11131121.pdf",
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (Source(Distributor.DIGIKEY, "EG5617-ND", 32_080),),
        ("E-Switch RA11131100, the same body without the marking",),
    ),
)

ROCKER_BODY_MM = POWER_SWITCH.require_body_mm()
ROCKER_FACE_MM = (21.0, 6.0, 15.0)
ROCKER_CUTOUT_MM = (19.4, 13.0)
ROCKER_PANEL_RANGE_MM = (1.25, 2.0)
ROCKER_TERMINAL_LENGTH_MM = 7.0
ROCKER_TERMINAL_PITCH_MM = 7.0
ROCKER_TERMINAL_WIDTH_MM = 4.8
ROCKER_TERMINAL_THICKNESS_MM = 0.8
