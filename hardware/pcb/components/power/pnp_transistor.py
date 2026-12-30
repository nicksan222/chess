"""onsemi MMBT3906LT1G: pulls the gate of the input switch up to the supply, which opens it."""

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
from shared.components import PNP_TRANSISTOR
from shared.electronics.pnp_transistor import PnpTransistorPin

PNP_TRANSISTOR_DEFINITION = ComponentDefinition(
    product=approved_product(PNP_TRANSISTOR, length_along_y=True),
    pin_type=PnpTransistorPin,
    courtyard=sot_23_courtyard(PNP_TRANSISTOR.require_envelope_mm()),
    routing=PackageRouting(signal_mm=2.0),
    land_pattern=sot_23_pattern(
        PnpTransistorPin.BASE, PnpTransistorPin.EMITTER, PnpTransistorPin.COLLECTOR
    ),
    markings=PackageMarkings(pin_one=Point(-1.0, 1.95), reference_at=Point(0.4, 2.85)),
    pin_roles=dict.fromkeys(PnpTransistorPin, PinRole.PASSIVE),
)


class PnpTransistor(BoardComponent[PnpTransistorPin]):
    """Place the transistor; it conducts from emitter to collector while its base is low."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        emitter: Net,
        base: Net,
        collector: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=PNP_TRANSISTOR_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                PnpTransistorPin.BASE: base,
                PnpTransistorPin.EMITTER: emitter,
                PnpTransistorPin.COLLECTOR: collector,
            },
        )
