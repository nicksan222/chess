"""Rubycon 16ZLH470MEFC8X11.5: 470 uF 16 V electrolytic, bulk store of a 5 V rail.

A round can on two wires. It stands on the underside of the board, where the case has
the height for it, and its leads are soldered on the top.
"""

from enum import StrEnum

from pcb.components.approved_product import approved_product
from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Model3D,
    ModelParameter,
    Net,
    PackageMarkings,
    Pad,
    PadKind,
    PadShape,
    PinRole,
    Placement,
    Point,
    Solid3D,
    SpiceModel,
)
from shared.components import CAP_470U
from shared.components.cap_470u import CAP_470U_LEAD_PITCH_MM

# Rubycon ZLH sheet, p2 "Dimensions", 8 mm can: lead diameter 0.6, lead pitch 3.5 +-0.5,
# diameter at most 8.5. It recommends no land. The hole is 0.3 mm wider than the lead,
# so the lead still passes when plating leaves the hole 0.08 mm small; the 0.4 mm of
# copper around it takes hand soldering.
_HOLE_MM = 0.9
_PAD_MM = 1.7
_LARGEST_DIAMETER_MM = 8.5
_CAN_DIAMETER_MM, _, _CAN_HEIGHT_MM = CAP_470U.require_body_mm()


class PolarizedCapacitorPin(StrEnum):
    """Pin 1 is the positive, longer lead; pin 2 is the negative, shorter one."""

    POSITIVE = "1"
    NEGATIVE = "2"


CAP_470U_DEFINITION = ComponentDefinition(
    product=approved_product(CAP_470U),
    pin_type=PolarizedCapacitorPin,
    courtyard=Courtyard(_LARGEST_DIAMETER_MM + 0.5, _LARGEST_DIAMETER_MM + 0.5),
    # Ideal capacitance only: no series resistance, leakage or reverse voltage.
    spice_model=SpiceModel(
        "capacitor",
        (PolarizedCapacitorPin.POSITIVE, PolarizedCapacitorPin.NEGATIVE),
        (ModelParameter("capacitance", 470e-6, "farad"),),
    ),
    land_pattern=LandPattern(
        PolarizedCapacitorPin,
        tuple(
            Pad(
                pin,
                Point(x_mm, 0),
                _PAD_MM,
                _PAD_MM,
                shape=shape,
                kind=PadKind.THROUGH_HOLE,
                drill_mm=_HOLE_MM,
                solder_mask_margin_mm=0.05,
            )
            for pin, x_mm, shape in (
                # The square pad shows the positive hole from both sides.
                (
                    PolarizedCapacitorPin.POSITIVE,
                    -CAP_470U_LEAD_PITCH_MM / 2,
                    PadShape.RECTANGLE,
                ),
                (
                    PolarizedCapacitorPin.NEGATIVE,
                    CAP_470U_LEAD_PITCH_MM / 2,
                    PadShape.CIRCLE,
                ),
            )
        ),
    ),
    model_3d=Model3D(
        (
            Solid3D(
                "Can",
                (_CAN_DIAMETER_MM, _CAN_DIAMETER_MM, _CAN_HEIGHT_MM),
                (0, 0, _CAN_HEIGHT_MM / 2),
                shape="cylinder",
            ),
        )
    ),
    # Beside the largest can, so both can be read on a finished board.
    markings=PackageMarkings(
        polarity=Point(-(_LARGEST_DIAMETER_MM / 2 + 0.75), 0),
        reference_at=Point(0, _LARGEST_DIAMETER_MM / 2 + 0.75),
    ),
    pin_roles=dict.fromkeys(PolarizedCapacitorPin, PinRole.PASSIVE),
)


class PolarizedCapacitor470Microfarad(BoardComponent[PolarizedCapacitorPin]):
    """Place the bulk capacitor; the names say which lead goes to the supply."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        positive: Net,
        negative: Net,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=CAP_470U_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                PolarizedCapacitorPin.POSITIVE: positive,
                PolarizedCapacitorPin.NEGATIVE: negative,
            },
        )
