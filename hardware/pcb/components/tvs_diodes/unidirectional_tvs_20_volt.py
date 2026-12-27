"""MDD SMBJ20A: the one-way surge clamp on the USB-C input.

Its cathode is on VBUS. It does not conduct in normal use; a surge that passes its
breakdown voltage of 22.2 to 24.5 V flows through it to ground. Turned around it would short the input.
"""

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
from shared.components import TVS_20V
from shared.electronics.passives import TvsDiodePin

# The MDD sheet draws the SMB case but no land. Littelfuse gives one for the same case
# in its SMBJ sheet (JC.07/04/25 v4, p5): pads at least 2.16 long and 2.26 wide, at most
# 2.74 apart. 2.30 apart leaves 0.51 of land outside the longest MDD part for the fillet.
_LAND = ChipLand(pad_length_mm=2.16, pad_width_mm=2.26, gap_mm=2.30)
_PRODUCT = approved_product(TVS_20V)

TVS_20V_DEFINITION = ComponentDefinition(
    product=_PRODUCT,
    pin_type=TvsDiodePin,
    courtyard=_LAND.courtyard(_PRODUCT.body_mm),
    # A surge of tens of amperes needs a wide stub and several vias to the ground plane.
    routing=PackageRouting(power_width_mm=1.0, power_via_count=3),
    land_pattern=_LAND.pattern(TvsDiodePin.CATHODE, TvsDiodePin.ANODE),
    # The dot is at the cathode, beside the corner of the body.
    markings=PackageMarkings(
        pin_one=Point(-3.2, 1.65), reference_at=Point(0, 2.8), body_outline=True
    ),
    pin_roles=dict.fromkeys(TvsDiodePin, PinRole.PASSIVE),
)


class UnidirectionalTvs20Volt(BoardComponent[TvsDiodePin]):
    """Place the clamp; the names say which end goes to the protected supply."""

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
            definition=TVS_20V_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={TvsDiodePin.CATHODE: cathode, TvsDiodePin.ANODE: anode},
        )
