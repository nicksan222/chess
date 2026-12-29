"""Vias that belong to no part: they join copper of one supply on two layers.

- The return current of a clock follows it from one ground plane to the other.
- +5V for the Pi spreads from its thin plane into the thick pour behind the openings.
"""

from itertools import product

from pcb.board.nets import BoardNet
from pcb.board.wiring.copper import POWER_COPPER, via
from pcb.harness import RouteStage

# One beside each layer change of the display clock and of the LED clock. Those are behind
# and in front of the Pi opening, and at both ends of the LED lanes. At the cable of the
# screen the via of the connector's own ground contact does it.
CLOCK_GROUND_VIAS = (
    (97.3, -179.5),
    (97.2, -220.0),
    (-48.6, -166.0),
    (-129.7, -164.6),
)

# The current changes sides along the whole pour, between the lanes of the other nets.
FIVE_VOLT_VIAS = (
    *product((-90, -70, -60, -50, -30, -10, 10, 30, 50, 70, 90, 110, 130), (-148.5,)),
    *product((-90, -70, -60, -40, -20, 0, 20, 40, 60, 90, 120, 130), (-160.0,)),
    *product((110, 118, 126, 134), (-180.0, -200.5)),
)


def stitching() -> RouteStage:
    return RouteStage(
        vias=(
            *(via(BoardNet.GROUND, at) for at in CLOCK_GROUND_VIAS),
            *(via(BoardNet.FIVE_VOLTS, at, POWER_COPPER) for at in FIVE_VOLT_VIAS),
        )
    )
