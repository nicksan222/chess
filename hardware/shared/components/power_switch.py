"""Approved product: the power rocker in the case wall (wired to the rocker header).

E-Switch drawing 38-RA11131121 rev H. It switches a small current, about 4 mA,
never that of the supply. Two parts-search sites call the RA1113 family obsolete;
DigiKey marks it active. Many makers build rockers for the same opening, with a face of
21 x 15 mm.
"""

from datetime import date

from shared.sourcing import Distributor, Lifecycle, Source, Sourcing

from .spec import part

POWER_SWITCH = part(
    "POWER_SWITCH",
    "Panel snap-in SPST rocker switch, 0.187 in quick-connect tabs, marked",
    "panel rocker 19.4 x 12.9 mm",
    "E-Switch",
    "RA11131121",
    (18.9, 12.9, 11.6),
    "https://configured-product-images.s3.amazonaws.com/2D/specs/RA11131121.pdf",
    sourcing=Sourcing(
        date(2026, 12, 24),
        Lifecycle.ACTIVE,
        (Source(Distributor.DIGIKEY, "EG5617-ND", 32_080),),
        (
            "E-Switch RA11131100, the same body without the marking",
            "ZF SRB22A2FBBNN: the same opening, tabs and marking",
            "Wuerth 471016264142: the same opening, two poles of which one is used, tabs 3 mm deeper",
            (
                "any one-pole on-off rocker for an opening of 19.4 x 12.9 mm in a 1.6 mm panel, "
                "with tabs of 4.8 x 0.8 mm"
            ),
        ),
    ),
)

# Width, height and depth behind the wall.
ROCKER_BODY_MM = POWER_SWITCH.require_body_mm()
ROCKER_FACE_MM = (21.0, 6.0, 15.0)
# Width and height of an opening that every named rocker accepts, for the panels below.
# E-Switch asks for 19.4 x 13.0 mm. ZF allows 19.4 to 19.5 x 12.9 to 13.05 mm (SRB sheet of
# 2024-08-06, page 2), Wuerth 19.4 x 12.9 to 13.0 mm (471016264142, revision 001.005).
ROCKER_CUTOUT_RANGE_MM = ((19.4, 19.5), (12.9, 13.0))
ROCKER_PANEL_RANGE_MM = (1.25, 2.0)
ROCKER_TERMINAL_LENGTH_MM = 7.0
ROCKER_TERMINAL_PITCH_MM = 7.0
ROCKER_TERMINAL_WIDTH_MM = 4.8
ROCKER_TERMINAL_THICKNESS_MM = 0.8
