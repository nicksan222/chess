"""onsemi TLV431BSN1T1G: holds 1.24 V for the comparators of the input switch.

Its reference and its cathode are one net on every board, so the class takes one name for both.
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
from shared.components import SHUNT_REFERENCE
from shared.electronics.shunt_reference import ShuntReferencePin

SHUNT_REFERENCE_DEFINITION = ComponentDefinition(
    product=approved_product(SHUNT_REFERENCE, length_along_y=True),
    pin_type=ShuntReferencePin,
    courtyard=sot_23_courtyard(SHUNT_REFERENCE.require_envelope_mm()),
    routing=PackageRouting(signal_mm=2.0),
    land_pattern=sot_23_pattern(
        ShuntReferencePin.REFERENCE, ShuntReferencePin.CATHODE, ShuntReferencePin.ANODE
    ),
    markings=PackageMarkings(pin_one=Point(-1.0, 1.95), reference_at=Point(0.4, 2.85)),
    pin_roles=dict.fromkeys(ShuntReferencePin, PinRole.PASSIVE),
)


class ShuntReference(BoardComponent[ShuntReferencePin]):
    """Place the reference; it holds ``output`` 1.24 V above ``ground``."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        output: Net,
        ground: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=SHUNT_REFERENCE_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                ShuntReferencePin.REFERENCE: output,
                ShuntReferencePin.CATHODE: output,
                ShuntReferencePin.ANODE: ground,
            },
        )
