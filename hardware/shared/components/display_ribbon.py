"""Approved product: ribbon with 14 wires between the board and the screen, by specification.

A row of 14 sockets, 2.54 mm apart, in one housing at each end, wired straight through: pin 1
to pin 1. Any cable maker crimps it from standard parts. Shops rarely have the finished one, so
the text is the specification. One housing for all 14, so that no wire can be plugged alone. The
ribbon has no key; at the screen the posts of the case keep it from sitting one pin off.

The housing is assumed: 14 x 2.54 mm long, 2.54 mm thick and 14 mm deep, the usual size. No page
gives the depth of a finished ribbon, so its first one is measured. A deeper housing leaves the
wires less room to bend between the screen and the floor of the case.
"""

from datetime import date

from shared.sourcing import Lifecycle, Sourcing

from .spec import part

DISPLAY_RIBBON = part(
    "DISPLAY_RIBBON",
    (
        "14-wire ribbon AWG 22 to 26, 200 mm, pin 1 to pin 1, one 1x14 socket housing at each "
        "end, about 14 mm deep, at most 14.5 mm"
    ),
    "1x14 P2.54 ribbon, socket to socket",
    "any cable maker",
    "ribbon 1x14 P2.54, socket to socket, 200 mm",
    sourcing=Sourcing(
        date(2026, 12, 30),
        Lifecycle.STANDARD,
        (),
        (
            (
                "Adafruit 4943: active and none in stock at DigiKey (1528-4943-ND), in stock at "
                "The Pi Hut (105619). Its housings are about 14 mm deep in the maker's photo, "
                "and no page gives the size"
            ),
            (
                "Ssighuyx Dupont 2.54 mm 1x14, female to female, 22 AWG, 200 mm, only after its "
                "housings were measured"
            ),
            "never 14 single wires: one wire in the wrong place puts 5 V on a signal",
        ),
    ),
)

DISPLAY_RIBBON_LENGTH_MM = 200.0
# Along the row, across it, and in the direction in which it is plugged.
DISPLAY_RIBBON_HOUSING_MM = (35.56, 2.54, 14.0)
# Below the plug at the screen the thickest wire then bends with a radius of 2.3 mm. From 15.2 mm
# on, the radius would be smaller than the wire is thick.
DISPLAY_RIBBON_HOUSING_DEEPEST_MM = 14.5
# Over the insulation, for the thickest wire of the specification: AWG 22 in Empire's data
# sheet of UL1007 wire (edition 20151209). AWG 26 has 1.3 mm.
DISPLAY_RIBBON_WIRE_DIAMETER_MM = 1.6
