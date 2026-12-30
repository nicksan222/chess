"""onsemi BSS138LT1G: joins one line of the touch bus on 3.3 V with its 5 V side.

The gate rests on 3.3 V. When either side pulls its line low the MOSFET opens, and the other
side follows; when both let go, each side rises to its own supply. Its body diode points from
the source to the drain, so 5 V never reach the Pi.

onsemi BSS138LT1/D Rev. 8, p5, "Soldering footprint": the land of `sot_23_land.py`.
"""

from pcb.components.approved_product import approved_product
from pcb.components.sot_23_land import sot_23_courtyard, sot_23_pattern
from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Net,
    PackageMarkings,
    PackageRouting,
    PinRole,
    Placement,
    Point,
)
from shared.components import TOUCH_BUS_MOSFET
from shared.electronics.touch_bus_mosfet import TouchBusMosfetPin

TOUCH_BUS_MOSFET_DEFINITION = ComponentDefinition(
    product=approved_product(TOUCH_BUS_MOSFET, length_along_y=True),
    pin_type=TouchBusMosfetPin,
    courtyard=sot_23_courtyard(TOUCH_BUS_MOSFET.require_envelope_mm()),
    routing=PackageRouting(signal_mm=3.0),
    land_pattern=sot_23_pattern(
        TouchBusMosfetPin.GATE, TouchBusMosfetPin.SOURCE, TouchBusMosfetPin.DRAIN
    ),
    # Between the header and the opening is no room for a name: the assembly drawing has it.
    markings=PackageMarkings(pin_one=Point(-1.05, 1.8)),
    pin_roles=dict.fromkeys(TouchBusMosfetPin, PinRole.PASSIVE),
)


class TouchBusMosfet(BoardComponent[TouchBusMosfetPin]):
    """Place one level shifter; each side of the line needs its own pull-up."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        low_side_supply: Net,
        low_side: Net,
        high_side: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=TOUCH_BUS_MOSFET_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                TouchBusMosfetPin.GATE: low_side_supply,
                TouchBusMosfetPin.SOURCE: low_side,
                TouchBusMosfetPin.DRAIN: high_side,
            },
        )
