"""Diodes 1N4148W-7-F: lets a small current pass one way at the input switch."""

from pcb.components.approved_product import approved_product
from pcb.components.chip_land import ChipLand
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
from shared.components import SIGNAL_DIODE
from shared.electronics.signal_diode import SignalDiodePin

# Diodes DS30086 Rev. 32-2, "Suggested pad layout": X, Y and what X1 leaves between the pads.
_LAND = ChipLand(pad_length_mm=0.9, pad_width_mm=0.95, gap_mm=2.25)

SIGNAL_DIODE_DEFINITION = ComponentDefinition(
    product=approved_product(SIGNAL_DIODE),
    pin_type=SignalDiodePin,
    courtyard=_LAND.courtyard(SIGNAL_DIODE.require_envelope_mm()),
    routing=PackageRouting(signal_mm=2.0),
    land_pattern=_LAND.pattern(SignalDiodePin.CATHODE, SignalDiodePin.ANODE),
    # The dot is at the cathode.
    markings=PackageMarkings(pin_one=Point(-1.6, 1.07), reference_at=Point(0.4, 1.6)),
    pin_roles=dict.fromkeys(SignalDiodePin, PinRole.PASSIVE),
)


class SignalDiode(BoardComponent[SignalDiodePin]):
    """Place the diode; it conducts from its anode to its cathode."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        cathode: Net,
        anode: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=SIGNAL_DIODE_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={SignalDiodePin.CATHODE: cathode, SignalDiodePin.ANODE: anode},
        )
