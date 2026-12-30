"""Littelfuse 1206L020YR: resettable fuse in the 5 V line of the screen.

It works both ways round. A ribbon that is plugged one pin off shorts 5 V to a signal ground;
the fuse then gets hot and passes only a trickle until the board is switched off.
"""

from pcb.components.approved_product import approved_product
from pcb.components.chip_land import ChipLand
from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Net,
    PinRole,
    Placement,
)
from pcb.harness.components.resistor import ResistorPin
from shared.components import SCREEN_FUSE

# Littelfuse 1206L sheet (2016-08-22), p4, "Pad layout": pads 1.00 long and 1.80
# wide, 1.80 apart.
_LAND = ChipLand(pad_length_mm=1.0, pad_width_mm=1.8, gap_mm=1.8)

SCREEN_FUSE_DEFINITION = ComponentDefinition(
    product=approved_product(SCREEN_FUSE),
    pin_type=ResistorPin,
    courtyard=_LAND.courtyard(SCREEN_FUSE.require_envelope_mm()),
    land_pattern=_LAND.pattern(ResistorPin.TERMINAL_A, ResistorPin.TERMINAL_B),
    pin_roles=dict.fromkeys(ResistorPin, PinRole.PASSIVE),
)


class ScreenFuse(BoardComponent[ResistorPin]):
    """Place the fuse between the supply of the board and that of the screen."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        supply: Net,
        protected: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=SCREEN_FUSE_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                ResistorPin.TERMINAL_A: supply,
                ResistorPin.TERMINAL_B: protected,
            },
        )
