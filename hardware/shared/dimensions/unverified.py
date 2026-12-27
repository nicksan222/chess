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
            "position of a 3B and 4B. Measure card, underside and socket heights on one "
            "board of each model used."
        ),
        "SCREEN_POST_POSITIONS_MM": (
            "Standoff places, height and M2.5 thread are read from the maker's STEP file. "
            "Try one screw and measure the four standoffs on the sample."
        ),
        "SCREEN_CABLE_RESERVE_MM": (
            "The path of the 50 mm cable and the side its contact 1 arrives on are "
            "calculated. Fit the sample cable and check pin 1 with a meter."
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
            "The glass outline is read from the maker's STEP file. Measure the sample "
            "before the plate is printed: the gap is 0.6 mm per side."
        ),
    }
)
