"""Dimensions that only a real part or a bench check can confirm.

The `proven` stage of the release command stays open while an entry is left: its gate
"Assumed dimensions" reads this list. The `prototype` stage only prints it. Remove an entry
once a citation or a measurement confirms the dimension. Each key must name a real
dimension constant (a shared test enforces it), and the reason says what is missing and
how to close it.
"""

from types import MappingProxyType

UNVERIFIED_DIMENSIONS = MappingProxyType(
    {
        "PI_MODELS": (
            "No official drawing gives the parts under a 3A+, 3B, 3B+ or 4B or the card "
            "position of a 3B and 4B. The body of a 5 is read from the maker's STEP file. "
            "Measure card, underside and socket heights on one board of each model used."
        ),
        "SCREEN_POST_POSITIONS_MM": (
            "The holes and heights of the module are read from the maker's drawing, "
            "+-0.2 mm. Several factories may build it: measure the four holes, the glass and "
            "the total height of 5.9 mm on a sample before the case is printed."
        ),
        "SCREEN_PICTURE_CENTRE_MM": (
            "The place of the lit area is read from the maker's drawings, +-0.2 mm. Measure "
            "on the sample how far the picture lies from the middle: 2.6 mm."
        ),
        "SCREEN_CABLE_RESERVE_MM": (
            "No maker draws the housings of the ribbon: 35.56 x 2.54 x 14 mm are assumed. "
            "Fit the sample ribbon and close the case over its slack."
        ),
        "TILE_PLATE_SCREEN_POCKETS_MM": (
            "The solder joints of the pins stand 1.19 mm above the module in its drawing "
            "and 2.58 mm in its STEP file. That file shows the cable of the touch panel but "
            "not that of the LCD panel, which is only in the sheet of the panel. Measure on "
            "the sample how high the joints and the cables stand, and how far out the cables."
        ),
        "CASE_USB_OPENING_X_MM": (
            "The USB-C plug body of the supply (12 x 7 mm) is not in its data sheet. "
            "Measure the plugs of both approved supplies."
        ),
        "CASE_ROCKER_BAY_DEPTH_MM": (
            "The rocker's lead with its push-on sockets is not drawn by its maker. "
            "50.5 mm behind the front face are kept free; fit the sample lead."
        ),
        "TILE_PLATE_SCREEN_OPENING_MM": (
            "The glass outline is read from the maker's drawing. Measure the sample "
            "before the plate is printed: the gap is 0.6 mm per side."
        ),
    }
)
