"""2-contact header for the lead of the power rocker (JST B2B-XH-A).

Dimensions follow the JST XH catalogue: header "Top entry type, 2 circuits" on page 3 and
the through-hole layout on page 1, tolerance +-0.05 mm. Package axes: seen from the
component side, the keying slots towards +Y, contact 1 towards -X, the origin in the
middle of the body. Page 1 draws its layout from the soldering side, mirrored to this.
"""

from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Net,
    NoConnect,
    PackageMarkings,
    Pad,
    PadKind,
    PadShape,
    PinRole,
    Placement,
    Point,
    Product,
)
from shared.components import ROCKER_HEADER
from shared.electronics.small_connectors import RockerHeaderPin

BODY_MM = ROCKER_HEADER.require_body_mm()

PITCH_MM = 2.50
# The posts stand 2.35 mm from the slotted side, not in the middle of the body.
POST_Y_MM = BODY_MM[1] / 2 - 2.35
# JST's hole for two circuits; larger ones get 0.9 mm. The post is 0.64 mm square.
HOLE_MM = 1.00
# JST gives no land. This ring of 0.40 mm takes the pull of the plug and leaves 0.70 mm
# between the lands.
LAND_MM = 1.80


def _post(pin: RockerHeaderPin, x_mm: float, shape: PadShape) -> Pad[RockerHeaderPin]:
    return Pad(
        pin,
        Point(x_mm, POST_Y_MM),
        LAND_MM,
        LAND_MM,
        PadKind.THROUGH_HOLE,
        shape,
        HOLE_MM,
        solder_mask_margin_mm=0.05,
    )


ROCKER_HEADER_DEFINITION = ComponentDefinition(
    product=Product(
        key=ROCKER_HEADER.key,
        manufacturer=ROCKER_HEADER.manufacturer,
        part_number=ROCKER_HEADER.mpn,
        package=ROCKER_HEADER.package,
        body_mm=BODY_MM,
        datasheet=ROCKER_HEADER.datasheet,
        description=ROCKER_HEADER.description,
    ),
    pin_type=RockerHeaderPin,
    courtyard=Courtyard(7.9, 6.25),
    land_pattern=LandPattern(
        RockerHeaderPin,
        (
            _post(RockerHeaderPin.SUPPLY, -PITCH_MM / 2, PadShape.RECTANGLE),
            _post(RockerHeaderPin.ENABLE, PITCH_MM / 2, PadShape.CIRCLE),
        ),
    ),
    markings=PackageMarkings(
        pin_one=Point(-4.40, POST_Y_MM),
        reference_at=Point(0.0, 3.90),
        body_outline=True,
    ),
    pin_roles=dict.fromkeys(RockerHeaderPin, PinRole.PASSIVE),
)


class RockerHeader2Pin(BoardComponent[RockerHeaderPin]):
    """The rocker's two wires; the rocker works either way round."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        supply: Net | NoConnect,
        enable: Net | NoConnect,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=ROCKER_HEADER_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={RockerHeaderPin.SUPPLY: supply, RockerHeaderPin.ENABLE: enable},
        )
